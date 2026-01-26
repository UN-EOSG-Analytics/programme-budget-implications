"""Post-process extractions to add final resolution symbols and follow-up reports."""
import json
import os
import re
from pathlib import Path

import requests
from dotenv import load_dotenv
from joblib import Memory
from tqdm import tqdm

load_dotenv()
memory = Memory(location=".cache", verbose=0)
AWS_API_URL = os.getenv("AWS_API_URL").rstrip("/")


@memory.cache
def _search_document_symbols(query: str, tag: str = "191", skip: int = 0, limit: int = 20) -> list:
    """UN Library /dev/list endpoint."""
    params = {"tag": tag, "query": query.strip(), "limit": limit, "skip": skip}
    res = requests.get(f"{AWS_API_URL}/dev/list", params=params)
    res.raise_for_status()
    return res.json()


def get_final_resolution(draft_symbol: str) -> str | None:
    """Find A/RES/ symbol linked to a draft resolution via 993__a field."""
    results = _search_document_symbols(draft_symbol, tag="993__a", limit=50)
    if not results:
        return None
    for r in results:
        symbols = r.get("191__a", [])
        for s in symbols:
            if s.startswith("A/RES/"):
                return s
    return None


def find_followup_reports(final_res_symbol: str) -> list[dict]:
    """Find SG reports that mention 'pursuant to resolution X' in notes (500__a)."""
    if not final_res_symbol:
        return []
    # Extract resolution number for search (e.g., "79/123" from "A/RES/79/123")
    match = re.search(r'A/RES/(\d+/\d+)', final_res_symbol)
    if not match:
        return []
    res_num = match.group(1)
    
    results = _search_document_symbols(f"*{res_num}*", tag="500__a", limit=100)
    reports = []
    for r in results:
        notes = r.get("500__a", [])
        # Check if any note mentions "pursuant to resolution"
        for note in notes:
            if "pursuant to" in note.lower() and res_num in note:
                symbols = r.get("191__a", [])
                title_a = (r.get("245__a") or [""])[0]
                title_b = (r.get("245__b") or [""])[0]
                title = f"{title_a} {title_b}".strip() if title_b else title_a
                date = (r.get("269__a") or [None])[0]
                for sym in symbols:
                    if sym.startswith("A/") and "/L." not in sym:
                        reports.append({"symbol": sym, "title": title, "date": date})
                break
    return reports


def enrich_extractions(input_path: Path, output_path: Path):
    """Add final resolution symbols and follow-up reports to extractions."""
    with open(input_path) as f:
        data = json.load(f)
    
    results = data.get("results", [])
    print(f"Enriching {len(results)} resolutions...")
    
    for r in tqdm(results, desc="Enriching"):
        draft = r.get("draft_resolution_symbol", "")
        
        # Get final resolution
        final = get_final_resolution(draft)
        r["final_resolution_symbol"] = final
        
        # Get follow-up reports
        r["followup_reports"] = find_followup_reports(final) if final else []
    
    # Count stats
    with_final = sum(1 for r in results if r.get("final_resolution_symbol"))
    with_reports = sum(1 for r in results if r.get("followup_reports"))
    
    print(f"Final resolutions found: {with_final}/{len(results)}")
    print(f"With follow-up reports: {with_reports}/{len(results)}")
    
    with open(output_path, 'w') as f:
        json.dump(data, f, indent=2, ensure_ascii=False)
    
    print(f"Saved to {output_path}")


if __name__ == "__main__":
    input_path = Path("data/pbi_combined_extractions.json")
    output_path = Path("data/pbi_combined_extractions.json")  # overwrite
    enrich_extractions(input_path, output_path)
