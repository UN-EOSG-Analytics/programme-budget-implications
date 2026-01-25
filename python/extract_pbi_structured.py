"""
PBI Structured Data Extraction using OpenAI Responses API
Extracts structured financial and mandate data from UN PBI documents.
"""

import asyncio
import json
import os
import re
from pathlib import Path
from typing import Optional

import aiolimiter
import backoff
from dotenv import load_dotenv
from openai import AsyncAzureOpenAI, RateLimitError, APITimeoutError
from pydantic import BaseModel, Field
from tqdm.asyncio import tqdm_asyncio

load_dotenv()

# Azure OpenAI async client
client = AsyncAzureOpenAI(
    azure_endpoint=os.getenv("AZURE_OPENAI_ENDPOINT"),
    api_key=os.getenv("AZURE_OPENAI_API_KEY"),
    api_version=os.getenv("AZURE_OPENAI_API_VERSION"),
)

MODEL = "gpt-5-mini"
rate_limiter = aiolimiter.AsyncLimiter(50, 60)  # 50 requests per minute


# ============================================================================
# PYDANTIC SCHEMA - Version 1
# ============================================================================

class OperativeParagraph(BaseModel):
    """A cited operative paragraph from the draft resolution."""
    number: int = Field(description="Paragraph number (e.g., 2, 3, 26)")
    action_verb: str = Field(description="Action verb: Decide, Request, Also decide, Call upon, etc.")
    summary: str = Field(description="Brief summary of what this paragraph mandates")


class AffectedProgramme(BaseModel):
    """A programme/budget section affected by this PBI."""
    programme_number: Optional[int] = Field(None, description="Programme number (e.g., 3, 18, 24)")
    programme_name: Optional[str] = Field(None, description="Programme name (e.g., Disarmament)")
    section_number: str = Field(description="Budget section number (e.g., 2, 4, 29C)")
    section_name: str = Field(description="Budget section name")
    implementing_entity: Optional[str] = Field(None, description="Department/Office implementing")


class CostByYear(BaseModel):
    """Cost breakdown for a specific year."""
    year: str = Field(description="Year or period (e.g., '2025', '2026', '2029_and_thereafter')")
    amount: float = Field(description="Amount in USD")


class CostBySection(BaseModel):
    """Cost breakdown by budget section."""
    section_number: str = Field(description="Budget section number")
    section_name: str = Field(description="Budget section name")
    costs_by_year: list[CostByYear] = Field(description="Costs broken down by year")
    total: Optional[float] = Field(None, description="Total for this section if calculable")


class CostComponent(BaseModel):
    """Individual cost component (e.g., documentation, webcasting)."""
    name: str = Field(description="Component name: documentation, interpretation, webcasting, experts, travel, posts, etc.")
    amount: float = Field(description="Amount in USD")
    year: Optional[str] = Field(None, description="Year if specified")


class PostRequirement(BaseModel):
    """Staff post requirement."""
    count: int = Field(description="Number of posts")
    grade: str = Field(description="Grade level: D-1, P-5, P-4, P-3, P-2, GS, etc.")
    title: Optional[str] = Field(None, description="Functional title")
    post_type: str = Field(description="Type: established, temporary, general_temporary_assistance")
    section_number: Optional[str] = Field(None, description="Budget section")
    duty_station: Optional[str] = Field(None, description="Location: Vienna, New York, Geneva, Nairobi")
    effective_date: Optional[str] = Field(None, description="Start date (YYYY-MM-DD or YYYY-MM)")
    end_date: Optional[str] = Field(None, description="End date if specified, null if open-ended")


class RecurrenceInfo(BaseModel):
    """Information about cost recurrence and duration."""
    recurrence_type: str = Field(description="one_time, annual_fixed_period, annual_open_ended, biennial, per_conference_cycle")
    start_year: Optional[int] = Field(None, description="First year of costs")
    end_year: Optional[int] = Field(None, description="Last year if finite, null if open-ended")
    has_sunset_clause: bool = Field(description="Whether there's an explicit end/sunset")
    sunset_description: Optional[str] = Field(None, description="Description of sunset/termination")


class AbsorptionInfo(BaseModel):
    """Information about whether costs can be absorbed."""
    can_absorb: bool = Field(description="Whether costs can be absorbed within existing budget")
    funding_mechanism: str = Field(description="contingency_fund, additional_appropriation, absorption_within_existing, financial_performance_report")
    absorption_statement: Optional[str] = Field(None, description="Key quote about absorption")


class PBIExtraction(BaseModel):
    """Complete extraction from a PBI document."""
    
    # Document identification
    symbol: str = Field(description="Document symbol (e.g., A/C.1/79/L.84)")
    session: Optional[int] = Field(None, description="GA session number")
    document_stage: str = Field(description="Stage: main_committee_pbi, fifth_committee_pbi, acabq_report, fifth_committee_report, fifth_committee_decision, consolidated_statement, ecosoc_pbi")
    originating_committee: Optional[str] = Field(None, description="First, Second, Third, Fourth, Sixth, ECOSOC, Plenary")
    
    # Related documents
    draft_resolution_symbol: Optional[str] = Field(None, description="Symbol of draft resolution (e.g., A/C.1/79/L.39)")
    draft_resolution_title: Optional[str] = Field(None, description="Title of draft resolution")
    
    # Agenda items
    substantive_agenda_item_number: Optional[str] = Field(None, description="Substantive agenda item number")
    substantive_agenda_item_title: Optional[str] = Field(None, description="Substantive agenda item title")
    budget_agenda_item_number: Optional[str] = Field(None, description="Budget agenda item number (usually 136-139)")
    
    # Mandate
    operative_paragraphs: list[OperativeParagraph] = Field(description="Cited operative paragraphs")
    mandate_summary: str = Field(description="Plain language summary of the mandate")
    
    # Affected programmes/sections
    affected_programmes: list[AffectedProgramme] = Field(description="Programmes and sections affected")
    
    # Costs
    total_cost_current_year: Optional[float] = Field(None, description="Total cost for current budget year in USD")
    total_cost_all_years: Optional[float] = Field(None, description="Total cost across all years if multi-year")
    costs_by_section: list[CostBySection] = Field(description="Costs broken down by budget section")
    cost_components: list[CostComponent] = Field(description="Individual cost components identified")
    staff_assessment_amount: Optional[float] = Field(None, description="Section 36 staff assessment amount")
    
    # Posts
    posts: list[PostRequirement] = Field(description="Staff posts requested")
    
    # Recurrence
    recurrence: Optional[RecurrenceInfo] = Field(None, description="Recurrence and duration information")
    
    # Absorption
    absorption: Optional[AbsorptionInfo] = Field(None, description="Absorption information")
    
    # Extraction quality
    extraction_confidence: str = Field(description="high, medium, low - confidence in extraction quality")
    extraction_notes: Optional[str] = Field(None, description="Notes about extraction challenges")


# ============================================================================
# EXTRACTION LOGIC
# ============================================================================

EXTRACTION_PROMPT = """You are an expert at extracting structured data from UN Programme Budget Implications (PBI) documents.

# BACKGROUND: What are PBIs?

Programme Budget Implications (PBIs) are official UN documents issued under Rule 153 of the GA Rules of Procedure. They estimate the financial impact of draft resolutions that mandate new or expanded activities.

## Document Flow

1. **Main Committee Stage**: Draft resolution submitted → Budget Division reviews → PBI issued to Main Committee (First, Second, Third, Fourth, or Sixth Committee)
2. **Fifth Committee Stage**: Same PBI resubmitted to Fifth Committee (budgetary oversight)
3. **ACABQ Review**: Advisory Committee on Administrative and Budgetary Questions reviews and reports
4. **Fifth Committee Decision**: Adopts decision on budget implications
5. **GA Plenary**: Final adoption with budget implications noted

## Standard PBI Structure (Modern Documents)

**Section I - Mandate**: Quotes specific operative paragraphs from the draft resolution that have budget implications
**Section II - Programme Relationship**: Maps mandate to budget section/programme (e.g., "programme 18, Economic and social development in Africa (A/79/6 (Sect. 18))")
**Section III - Activities/Deliverables**: What the Secretariat must do to implement
**Section IV - Resource Requirements**: Itemized costs, posts, duration, recurrence

# DOCUMENT STAGE CLASSIFICATION

Classify based on CONTENT, not just symbol:

| Stage | Key Indicators | Symbol Pattern |
|-------|---------------|----------------|
| main_committee_pbi | "Statement submitted by the Secretary-General in accordance with rule 153" to First/Second/Third/Fourth/Sixth Committee | A/C.1/XX/L.YY, A/C.2/XX/L.YY, etc. |
| fifth_committee_pbi | Same SG statement but to Fifth Committee | A/C.5/XX/YY (no /L.) |
| acabq_report | "Report of the Advisory Committee on Administrative and Budgetary Questions" | A/XX/7/Add.YY |
| fifth_committee_report | "Report of the Fifth Committee", contains "Decision of the Fifth Committee" | A/XX/YYY (just session/number) |
| fifth_committee_decision | "Draft decisions submitted by the Chair" | A/C.5/XX/L.YY |
| consolidated_statement | "Contingency fund: consolidated statement" | A/C.5/XX/YY |
| ecosoc_pbi | PBI for ECOSOC resolutions | E/XXXX/L.YY |

# COMMITTEE IDENTIFICATION

| Committee | Number | Typical Topics |
|-----------|--------|---------------|
| First | C.1 | Disarmament, international security |
| Second | C.2 | Economic/financial matters |
| Third | C.3 | Social, humanitarian, human rights |
| Fourth | C.4 | Special political, decolonization |
| Fifth | C.5 | Administrative/budgetary (reviews all PBIs) |
| Sixth | C.6 | Legal matters |

# BUDGET SECTIONS (Common)

| Section | Name | Typical Implementing Entity |
|---------|------|---------------------------|
| 2 | General Assembly and ECOSOC affairs, conference management | DGACM |
| 3 | Political affairs | DPPA, DPO |
| 4 | Disarmament | ODA (Office for Disarmament Affairs) |
| 8 | Legal affairs | OLA |
| 9 | Economic and social affairs | DESA |
| 10-18 | Regional commissions (ECA, ESCAP, ESCWA, ECLAC, ECE) | Various |
| 24 | Human rights | OHCHR |
| 28 | Global communications | DGC |
| 29 | Management and support services | DOS, OICT |
| 29C | Office of Information and Communications Technology | OICT |
| 36 | Staff assessment | (Always offset by income section 1) |
| 37 | Income section 1 | (Offsets staff assessment) |

# COST EXTRACTION

## Multi-Year Costs
Documents often show costs in tables with columns for each year:
- "2025" column = costs for 2025
- "2026" column = costs for 2026
- "2027 and thereafter" = recurring annual cost

## Cost Components
- **Posts**: Staff positions (P-5, P-4, P-3, P-2/1, GS grades)
- **Non-post costs**: Travel, consultants, contractual services, equipment, supplies
- **Conference servicing**: Documentation (translation, editing), interpretation, meeting services
- **One-time vs recurring**: Initial setup costs vs annual operating costs

## Recurrence Patterns
| Pattern | Indicator Phrases |
|---------|------------------|
| one_time | "one-time cost", "initial requirement", "non-recurrent" |
| annual_fixed_period | Specific year range: "for 2025-2027", "for the period 2025-2028" |
| annual_open_ended | "per annum", "annually", "and beyond", "on a continuing basis" |
| biennial | "biennium 2024-2025", "biennial" |
| per_conference_cycle | Conference-related costs |

# POST EXTRACTION

## CRITICAL: Create SEPARATE entries for each grade level
If a document lists "1 P-5, 4 P-4, 9 P-3, 1 P-2, 8 GS" create 5 separate post entries:
- {"count": 1, "grade": "P-5", ...}
- {"count": 4, "grade": "P-4", ...}
- {"count": 9, "grade": "P-3", ...}
- {"count": 1, "grade": "P-2", ...}
- {"count": 8, "grade": "GS-OL", ...}

## Grade Levels - Use ONLY these normalized values:
- **D-2**: Director level 2
- **D-1**: Director level 1
- **P-5**: Senior Professional
- **P-4**: Professional mid-level
- **P-3**: Professional entry-mid
- **P-2**: Associate Professional
- **P-1**: Junior Professional
- **GS-PL**: General Service Principal Level
- **GS-OL**: General Service Other Level
- **LL**: Local Level (field missions)
- **NO-A, NO-B, NO-C**: National Professional Officer levels

## Post Types
- **established**: Permanent posts in regular budget
- **temporary**: Fixed-term posts
- **general_temporary_assistance**: GTA - short-term needs

## Effective Dates
Use ISO format when possible: YYYY-MM-DD or YYYY-MM or YYYY

# ABSORPTION

Standard phrases:
- CANNOT absorb: "not possible to identify activities that could be terminated", "no provisions exist", "additional appropriation would be required"
- CAN absorb: "can be accommodated within existing resources", "absorbed within the appropriation"

## Funding Mechanisms
- **contingency_fund**: Charge against the 0.75% contingency fund
- **additional_appropriation**: Requires GA to appropriate additional funds
- **absorption_within_existing**: Within approved budget
- **financial_performance_report**: Reported in end-of-biennium performance

# EXTRACTION GUIDELINES

1. **Extract only what's explicitly stated** - don't infer or calculate
2. **Use exact amounts** when given in dollars
3. **Note uncertainties** in extraction_notes
4. **For operative paragraphs**: Only extract if the document explicitly cites "operative paragraph X" from a draft resolution
5. **For ACABQ reports**: They review/comment on SG's PBI, often don't have their own costs
6. **For Fifth Committee reports**: Final decisions, may just note "no additional appropriations required"
7. **Multi-language documents**: Extract from English portion

Extract all information present in the document according to the schema."""


def make_schema_strict(schema: dict) -> dict:
    """Make schema compatible with OpenAI strict mode:
    - Add additionalProperties: false to all objects
    - Add all properties to required array
    """
    if isinstance(schema, dict):
        if schema.get("type") == "object" and "properties" in schema:
            schema["additionalProperties"] = False
            # Make all properties required
            schema["required"] = list(schema["properties"].keys())
        
        # Process $defs
        if "$defs" in schema:
            for def_name, def_schema in schema["$defs"].items():
                make_schema_strict(def_schema)
        
        # Process nested structures
        for key, value in schema.items():
            if isinstance(value, dict):
                make_schema_strict(value)
            elif isinstance(value, list):
                for item in value:
                    if isinstance(item, dict):
                        make_schema_strict(item)
    return schema


def get_strict_schema() -> dict:
    """Get the JSON schema compatible with OpenAI strict mode."""
    schema = PBIExtraction.model_json_schema()
    return make_schema_strict(schema)


@backoff.on_exception(
    backoff.expo,
    (RateLimitError, APITimeoutError),
    max_tries=5,
    max_time=300,
    jitter=backoff.random_jitter,
)
async def extract_pbi(text: str, symbol: str, schema: dict) -> dict:
    """Extract structured data from a PBI document."""
    async with rate_limiter:
        response = await client.chat.completions.create(
            model=MODEL,
            messages=[
                {"role": "system", "content": EXTRACTION_PROMPT},
                {"role": "user", "content": f"Extract structured data from this PBI document:\n\n{text[:30000]}"}
            ],
            response_format={
                "type": "json_schema",
                "json_schema": {"name": "pbi_extraction", "strict": True, "schema": schema}
            },
        )
    result = json.loads(response.choices[0].message.content)
    result["_source_symbol"] = symbol
    return result


def get_session_from_symbol(symbol: str) -> Optional[int]:
    """Extract session number from document symbol."""
    match = re.search(r'/C\.\d+/(\d+)/', symbol)
    if match:
        return int(match.group(1))
    match = re.search(r'^A/(\d+)/', symbol)
    if match:
        return int(match.group(1))
    return None


def categorize_document(symbol: str) -> str:
    """Categorize document by symbol pattern."""
    if re.match(r'A/C\.[1-4,6]/', symbol):
        return "main_committee_pbi"
    elif symbol.startswith('A/C.5/') and '/L.' in symbol:
        return "fifth_committee_decision"
    elif symbol.startswith('A/C.5/'):
        return "fifth_committee_pbi"
    elif '/7/Add' in symbol.upper() or '/7/ADD' in symbol:
        return "acabq_report"
    elif symbol.startswith('E/'):
        return "ecosoc_pbi"
    return "other"


def get_session(doc: dict) -> int | None:
    """Extract session number from document symbol or metadata."""
    symbol = doc.get('symbol', '')
    # Try A/C.X/YY/ pattern
    match = re.search(r'/C\.\d+/(\d+)/', symbol)
    if match:
        return int(match.group(1))
    # Try A/YY/ pattern
    match = re.search(r'^A/(\d+)/', symbol)
    if match:
        return int(match.group(1))
    # Try E/YYYY pattern for ECOSOC
    match = re.search(r'^E/(\d{4})/', symbol)
    if match:
        year = int(match.group(1))
        return year - 1945  # Approximate session
    return None


def filter_by_sessions(data: list[dict], sessions: list[int]) -> list[dict]:
    """Filter documents to only include specified sessions."""
    filtered = []
    for d in data:
        if not d.get('text') or len(d.get('text', '')) < 500:
            continue
        session = get_session(d)
        if session and session in sessions:
            filtered.append(d)
    return filtered


def sample_documents(data: list[dict], n_per_category: int = 20) -> list[dict]:
    """Sample documents from each category."""
    categories = {}
    for d in data:
        if not d.get('text') or len(d.get('text', '')) < 500:
            continue
        cat = categorize_document(d.get('symbol', ''))
        if cat not in categories:
            categories[cat] = []
        categories[cat].append(d)
    
    sampled = []
    for cat, docs in categories.items():
        sampled.extend(docs[:n_per_category])
        print(f"  {cat}: {min(len(docs), n_per_category)} documents")
    
    return sampled


async def extract_single(doc: dict, schema: dict) -> tuple[dict | None, dict | None]:
    """Extract single document, return (result, error)."""
    symbol = doc.get('symbol', 'unknown')
    text = doc.get('text', '')
    if not text:
        return None, None
    try:
        result = await extract_pbi(text, symbol, schema)
        result["_original_metadata"] = {
            "proper_title": doc.get("proper_title"),
            "agenda_item_number": doc.get("agenda_item_number"),
            "agenda_item_title": doc.get("agenda_item_title"),
        }
        return result, None
    except Exception as e:
        return None, {"symbol": symbol, "error": str(e)}


async def run_extraction(data_path: Path, output_path: Path, n_per_category: int = 20):
    """Run extraction on sampled documents."""
    print(f"Loading data from {data_path}...")
    data = json.loads(data_path.read_text())
    
    print(f"Sampling {n_per_category} documents per category...")
    sampled = sample_documents(data, n_per_category)
    print(f"Total sampled: {len(sampled)}")
    
    schema = get_strict_schema()
    tasks = [extract_single(doc, schema) for doc in sampled]
    outcomes = await tqdm_asyncio.gather(*tasks, desc="Extracting")
    
    results = [r for r, _ in outcomes if r]
    errors = [e for _, e in outcomes if e]
    
    output = {
        "extraction_version": 1,
        "total_processed": len(sampled),
        "successful": len(results),
        "errors": len(errors),
        "results": results,
        "error_details": errors,
    }
    
    output_path.write_text(json.dumps(output, indent=2, ensure_ascii=False))
    print(f"\nSaved {len(results)} extractions to {output_path}")
    return output


async def run_extraction_by_sessions(data_path: Path, output_path: Path, sessions: list[int]):
    """Run extraction on all documents from specified sessions."""
    print(f"Loading data from {data_path}...")
    data = json.loads(data_path.read_text())
    
    print(f"Filtering to sessions {sessions}...")
    filtered = filter_by_sessions(data, sessions)
    
    # Count by category
    categories = {}
    for d in filtered:
        cat = categorize_document(d.get('symbol', ''))
        categories[cat] = categories.get(cat, 0) + 1
    for cat, count in sorted(categories.items()):
        print(f"  {cat}: {count} documents")
    print(f"Total: {len(filtered)} documents")
    
    schema = get_strict_schema()
    tasks = [extract_single(doc, schema) for doc in filtered]
    outcomes = await tqdm_asyncio.gather(*tasks, desc="Extracting")
    
    results = [r for r, _ in outcomes if r]
    errors = [e for _, e in outcomes if e]
    
    output = {
        "extraction_version": 5,
        "sessions": sessions,
        "total_processed": len(filtered),
        "successful": len(results),
        "errors": len(errors),
        "results": results,
        "error_details": errors,
    }
    
    output_path.write_text(json.dumps(output, indent=2, ensure_ascii=False))
    print(f"\nSaved {len(results)} extractions to {output_path}")
    return output


def evaluate_extraction(extraction: dict, original: dict) -> dict:
    """Compare extraction with original metadata for evaluation."""
    eval_result = {
        "symbol": extraction.get("symbol"),
        "checks": {}
    }
    
    # Check draft resolution symbol extraction
    orig_title = original.get("proper_title", "")
    res_match = re.search(r'A/C\.\d+/\d+/L\.\d+(?:/Rev\.\d+)?', orig_title)
    if res_match:
        expected_res = res_match.group(0)
        extracted_res = extraction.get("draft_resolution_symbol")
        eval_result["checks"]["draft_resolution"] = {
            "expected": expected_res,
            "extracted": extracted_res,
            "match": expected_res == extracted_res
        }
    
    # Check agenda items
    orig_agenda = original.get("agenda_item_number", [])
    if orig_agenda:
        eval_result["checks"]["agenda_items"] = {
            "expected": orig_agenda,
            "extracted": [
                extraction.get("substantive_agenda_item_number"),
                extraction.get("budget_agenda_item_number")
            ]
        }
    
    return eval_result


if __name__ == "__main__":
    data_path = Path("data/pbis.json")
    output_path = Path("data/pbi_extractions_2023_2025.json")
    
    # Sessions 78 (2023), 79 (2024), 80 (2025)
    asyncio.run(run_extraction_by_sessions(data_path, output_path, sessions=[78, 79, 80]))
