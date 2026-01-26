"""
PBI Combined Extraction - Process all stages of a resolution together.
Groups documents by draft resolution and extracts with full workflow context.
"""

import asyncio
import json
import os
import re
from collections import defaultdict
from pathlib import Path
from typing import Optional

import aiolimiter
import backoff
from dotenv import load_dotenv
from openai import AsyncAzureOpenAI, RateLimitError, APITimeoutError
from pydantic import BaseModel, Field
from tqdm.asyncio import tqdm_asyncio

load_dotenv()

client = AsyncAzureOpenAI(
    azure_endpoint=os.getenv("AZURE_OPENAI_ENDPOINT"),
    api_key=os.getenv("AZURE_OPENAI_API_KEY"),
    api_version=os.getenv("AZURE_OPENAI_API_VERSION"),
)

MODEL = "gpt-5-mini"
rate_limiter = aiolimiter.AsyncLimiter(50, 60)

# ============================================================================
# SCHEMA - Resolution-level with embedded stages
# ============================================================================

class OperativeParagraph(BaseModel):
    number: int = Field(description="Paragraph number")
    action_verb: str = Field(description="Action verb (first word): Decides, Requests, etc.")
    summary: str = Field(description="VERBATIM text from document starting with the action verb. Copy exactly as written, e.g. 'Requests the Secretary-General to submit a report...'. Do NOT paraphrase or summarize.")


class AffectedProgramme(BaseModel):
    section_number: str = Field(description="Budget section number (e.g., 2, 4, 29C)")
    section_name: str = Field(description="Budget section name")
    programme_number: Optional[int] = Field(None, description="Programme number if applicable")
    implementing_entity: Optional[str] = Field(None, description="Department/Office")


class CostByYear(BaseModel):
    year: str = Field(description="Year (e.g., '2025') or 'total'")
    amount: float = Field(description="Amount in USD")


class SectionCost(BaseModel):
    section_number: str = Field(description="Budget section number")
    section_name: str = Field(description="Budget section name")
    costs_by_year: list[CostByYear] = Field(description="Amounts by year")


class CostComponent(BaseModel):
    name: str = Field(description="Component: documentation, interpretation, webcasting, experts, travel, posts, etc.")
    amount: float = Field(description="Amount in USD")
    year: Optional[str] = Field(None, description="Year if specified")


class PostRequirement(BaseModel):
    count: int = Field(description="Number of posts")
    grade: str = Field(description="Grade: D-2, D-1, P-5, P-4, P-3, P-2, P-1, GS-PL, GS-OL, LL, NO-A, NO-B, NO-C")
    title: Optional[str] = Field(None, description="Functional title")
    post_type: str = Field(description="established, temporary, general_temporary_assistance")
    section_number: Optional[str] = Field(None, description="Budget section")
    duty_station: Optional[str] = Field(None, description="Location")


class RecurrenceInfo(BaseModel):
    recurrence_type: str = Field(description="one_time, annual_fixed_period, annual_open_ended, biennial")
    start_year: Optional[int] = Field(None)
    end_year: Optional[int] = Field(None, description="Null if open-ended")
    has_sunset_clause: bool = Field(description="Explicit end date?")
    sunset_description: Optional[str] = Field(None)


class AbsorptionInfo(BaseModel):
    can_absorb: bool = Field(description="Can costs be absorbed within existing budget?")
    funding_mechanism: str = Field(description="contingency_fund, additional_appropriation, absorption, financial_performance")
    statement: Optional[str] = Field(None, description="Key quote about funding")


class StageExtraction(BaseModel):
    """Data specific to one workflow stage."""
    stage_type: str = Field(description="main_committee_pbi, fifth_committee_pbi, acabq_report, fifth_committee_report")
    document_symbol: str = Field(description="Document symbol for this stage")
    
    # Costs at this stage
    total_cost: Optional[float] = Field(None, description="Total cost stated at this stage")
    costs_by_section: list[SectionCost] = Field(description="Breakdown by section")
    cost_components: list[CostComponent] = Field(description="Individual components")
    staff_assessment: Optional[float] = Field(None, description="Section 36 amount")
    
    # Posts at this stage
    posts: list[PostRequirement] = Field(description="Posts requested/approved")
    
    # Stage-specific info
    recommendation: Optional[str] = Field(None, description="ACABQ: recommendation summary")
    decision: Optional[str] = Field(None, description="Fifth Committee: decision summary")
    absorption: Optional[AbsorptionInfo] = Field(None)


class CostChange(BaseModel):
    """Documents a change in costs between stages."""
    from_stage: str = Field(description="Earlier stage type")
    to_stage: str = Field(description="Later stage type")
    amount_change: float = Field(description="Difference in USD (negative = reduction)")
    reason: Optional[str] = Field(None, description="Reason for change if stated")


class PBIResolution(BaseModel):
    """Complete extraction for a draft resolution across all workflow stages."""
    
    # Resolution identification
    draft_resolution_symbol: str = Field(description="Draft resolution symbol (e.g., A/C.1/79/L.39)")
    title: str = Field(description="Resolution title")
    session: int = Field(description="GA session number")
    originating_committee: str = Field(description="First, Second, Third, Fourth, Sixth, Plenary")
    
    # Agenda
    substantive_agenda_item: Optional[str] = Field(None, description="Substantive agenda item")
    budget_agenda_item: Optional[str] = Field(None, description="Budget agenda item (136-139)")
    
    # Mandate (constant across stages)
    operative_paragraphs: list[OperativeParagraph] = Field(description="Cited operative paragraphs with budget implications")
    mandate_summary: str = Field(description="Plain language summary of what the resolution does")
    
    # Affected programmes (constant)
    affected_programmes: list[AffectedProgramme] = Field(description="Budget sections affected")
    
    # Recurrence (constant)
    recurrence: Optional[RecurrenceInfo] = Field(None)
    
    # Workflow stages
    stages: list[StageExtraction] = Field(description="Extraction from each workflow stage")
    
    # Cross-stage analysis
    cost_changes: list[CostChange] = Field(description="Changes between stages (e.g., ACABQ reductions)")
    final_approved_cost: Optional[float] = Field(None, description="Final approved amount from last stage")
    final_approved_posts: int = Field(description="Final total posts approved")
    
    # Quality
    extraction_confidence: str = Field(description="high, medium, low")
    extraction_notes: Optional[str] = Field(None, description="Notes about extraction")


# ============================================================================
# PRE-GROUPING
# ============================================================================

DRAFT_RES_PATTERN = re.compile(r'A/(?:C\.\d+/)?\d+/L\.\d+(?:/Rev\.\d+)?')

def extract_draft_resolution(doc: dict) -> Optional[str]:
    """Extract draft resolution symbol from proper_title."""
    title = doc.get('proper_title', '') or ''
    match = DRAFT_RES_PATTERN.search(title)
    return match.group(0) if match else None


def group_by_resolution(pbis: list[dict]) -> dict[str, list[dict]]:
    """Group PBI documents by draft resolution symbol."""
    groups = defaultdict(list)
    for doc in pbis:
        draft_res = extract_draft_resolution(doc)
        if draft_res:
            groups[draft_res].append(doc)
    return dict(groups)


def get_stage_type(symbol: str) -> str:
    """Determine document stage from symbol."""
    if '/C.1/' in symbol or '/C.2/' in symbol or '/C.3/' in symbol or '/C.4/' in symbol or '/C.6/' in symbol:
        if '/L.' in symbol:
            return 'main_committee_pbi'
    if '/C.5/' in symbol:
        if '/L.' in symbol:
            return 'fifth_committee_decision'
        return 'fifth_committee_pbi'
    if '/7/Add' in symbol.upper() or '/7/ADD' in symbol:
        return 'acabq_report'
    # A/XX/NNN format - usually Fifth Committee report to GA
    if re.match(r'A/\d+/\d+$', symbol):
        return 'fifth_committee_report'
    return 'other'


STAGE_ORDER = {
    'main_committee_pbi': 1,
    'fifth_committee_pbi': 2,
    'acabq_report': 3,
    'fifth_committee_report': 4,
    'fifth_committee_decision': 5,
    'other': 99,
}

# ============================================================================
# PROMPT
# ============================================================================

EXTRACTION_PROMPT = """You are extracting structured data from UN Programme Budget Implication (PBI) documents.

## Task
Extract comprehensive financial and mandate information from all provided documents, which represent different stages of the same draft resolution's budget process.

## Draft Resolution
Symbol: {draft_resolution}

## PBI Workflow Context
Documents progress through these stages:
1. **Main Committee PBI** (A/C.X/YY/L.ZZ): Secretary-General's initial statement to the Main Committee
2. **Fifth Committee PBI** (A/C.5/YY/NN): Secretary-General's statement to the Fifth Committee
3. **ACABQ Report** (A/YY/7/Add.NN): Advisory Committee review and recommendations
4. **Fifth Committee Report** (A/YY/NNN): Fifth Committee's report to the General Assembly

Costs often DECREASE through stages as ACABQ recommends efficiencies. This is normal - capture each stage's figures.

## Extraction Guidelines

### Resolution-Level (extract once, from any/all documents):
- Title, mandate summary (AI-generated plain language summary), operative paragraphs
- Affected budget sections/programmes
- Recurrence pattern (one-time vs ongoing)

### Operative Paragraphs (IMPORTANT):
- Copy the operative paragraph text VERBATIM from the document
- The documents contain the Secretary-General's summary of the relevant OPs - extract that text exactly as written
- Do NOT paraphrase, condense, or rewrite - copy the exact wording

### Stage-Level (extract separately for each stage):
- Total cost stated at that stage
- Breakdown by budget section with year-by-year amounts
- Cost components (documentation, travel, experts, etc.)
- Staff posts with grade, count, type, location
- ACABQ recommendations / Fifth Committee decisions
- Absorption/funding information

### Cost Details
- Extract EXACT amounts from tables
- Include breakdowns by section AND by year
- Note staff assessment (Section 36) separately
- Capture future year projections

### Post Details
- Create SEPARATE entries for each grade level
- Use normalized grades: D-2, D-1, P-5, P-4, P-3, P-2, P-1, GS-PL, GS-OL, LL, NO-A, NO-B, NO-C
- Include post type: established, temporary, general_temporary_assistance

### Cross-Stage Changes
- If ACABQ reduces costs, note the change amount and reason
- Track how figures evolve through the workflow

## Documents to Extract From:

"""


def build_prompt(draft_res: str, docs: list[dict]) -> str:
    """Build extraction prompt with all documents for a resolution."""
    prompt = EXTRACTION_PROMPT.format(draft_resolution=draft_res)
    
    # Sort docs by stage order
    docs_sorted = sorted(docs, key=lambda d: STAGE_ORDER.get(get_stage_type(d['symbol']), 99))
    
    for doc in docs_sorted:
        stage = get_stage_type(doc['symbol'])
        text = doc.get('text', '') or ''
        if len(text) > 40000:  # Truncate very long docs
            text = text[:40000] + "\n[... truncated ...]"
        
        prompt += f"\n### Stage: {stage}\n"
        prompt += f"Document: {doc['symbol']}\n"
        prompt += f"Title: {doc.get('proper_title', 'N/A')}\n"
        prompt += f"---\n{text}\n---\n"
    
    return prompt


# ============================================================================
# EXTRACTION
# ============================================================================

def make_schema_strict(schema: dict) -> dict:
    """Recursively make all properties required for OpenAI strict mode."""
    if schema.get("type") == "object" and "properties" in schema:
        schema["required"] = list(schema["properties"].keys())
        schema["additionalProperties"] = False
        for prop in schema["properties"].values():
            make_schema_strict(prop)
    if schema.get("type") == "array" and "items" in schema:
        make_schema_strict(schema["items"])
    if "anyOf" in schema:
        for sub in schema["anyOf"]:
            make_schema_strict(sub)
    if "$defs" in schema:
        for defn in schema["$defs"].values():
            make_schema_strict(defn)
    return schema


@backoff.on_exception(backoff.expo, (RateLimitError, APITimeoutError), max_tries=5, max_time=300)
async def extract_resolution(draft_res: str, docs: list[dict], schema: dict) -> dict:
    """Extract structured data for a resolution group."""
    async with rate_limiter:
        prompt = build_prompt(draft_res, docs)
        
        response = await client.chat.completions.create(
            model=MODEL,
            messages=[
                {"role": "system", "content": "You extract structured data from UN budget documents. Be precise with numbers."},
                {"role": "user", "content": prompt}
            ],
            response_format={"type": "json_schema", "json_schema": {"name": "PBIResolution", "strict": True, "schema": schema}},
            timeout=180,
        )
        
        return json.loads(response.choices[0].message.content)


async def extract_single(draft_res: str, docs: list[dict], schema: dict) -> tuple[str, dict | None, str | None]:
    """Extract a single resolution group, return (draft_res, result, error)."""
    try:
        result = await extract_resolution(draft_res, docs, schema)
        result['_source_documents'] = [d['symbol'] for d in docs]
        result['_document_count'] = len(docs)
        return (draft_res, result, None)
    except Exception as e:
        return (draft_res, None, str(e))


async def run_extraction(data_path: Path, output_path: Path, sessions: list[int] | None = None, limit: int | None = None):
    """Run extraction on grouped resolutions."""
    # Load data
    with open(data_path) as f:
        pbis = json.load(f)
    
    # Filter by session if specified
    if sessions:
        def get_session(doc: dict) -> int | None:
            symbol = doc.get('symbol', '')
            match = re.search(r'A/(?:C\.\d+/)?(\d+)/', symbol)
            if match:
                s = int(match.group(1))
                return s if 50 <= s <= 99 else None
            return None
        
        pbis = [d for d in pbis if get_session(d) in sessions]
    
    # Filter to standard PBIs only
    pbis = [d for d in pbis if extract_draft_resolution(d)]
    
    # Group by resolution
    groups = group_by_resolution(pbis)
    print(f"Found {len(groups)} resolution groups from {len(pbis)} documents")
    
    # Apply limit if specified
    if limit:
        groups = dict(list(groups.items())[:limit])
        print(f"Limited to {len(groups)} groups")
    
    # Prepare schema
    schema = PBIResolution.model_json_schema()
    make_schema_strict(schema)
    
    # Run extractions
    tasks = [extract_single(draft_res, docs, schema) for draft_res, docs in groups.items()]
    results_raw = await tqdm_asyncio.gather(*tasks, desc="Extracting")
    
    # Process results
    results = []
    errors = []
    for draft_res, result, error in results_raw:
        if result:
            results.append(result)
        else:
            errors.append({"draft_resolution": draft_res, "error": error})
    
    # Save
    output = {
        "extraction_version": 7,
        "schema": "combined_resolution",
        "sessions": sessions,
        "total_resolutions": len(results),
        "total_errors": len(errors),
        "results": results,
        "errors": errors,
    }
    
    with open(output_path, 'w') as f:
        json.dump(output, f, indent=2, ensure_ascii=False)
    
    print(f"Saved {len(results)} resolutions to {output_path}")
    print(f"Errors: {len(errors)}")


if __name__ == "__main__":
    data_path = Path("data/pbis.json")
    output_path = Path("data/pbi_combined_extractions.json")
    
    # Extract sessions 75-80 (2020-2025)
    asyncio.run(run_extraction(data_path, output_path, sessions=[75, 76, 77, 78, 79, 80]))
