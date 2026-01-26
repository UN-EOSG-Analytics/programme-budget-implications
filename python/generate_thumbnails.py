"""Generate thumbnails for follow-up report PDFs."""
import json
import os
from pathlib import Path

import requests
import pymupdf
from dotenv import load_dotenv
from joblib import Memory
from tqdm import tqdm

load_dotenv()
memory = Memory(location=".cache", verbose=0)
AWS_API_URL = os.getenv("AWS_API_URL").rstrip("/")

THUMBNAIL_DIR = Path("public/thumbnails")
THUMBNAIL_WIDTH = 200  # pixels


@memory.cache
def get_pdf_bytes(symbol: str) -> bytes | None:
    """Fetch PDF for a document symbol."""
    url = f"{AWS_API_URL}/dev/en/{symbol}"
    try:
        res = requests.get(url, timeout=30)
        res.raise_for_status()
        return res.content
    except Exception as e:
        print(f"  Failed to fetch {symbol}: {e}")
        return None


def generate_thumbnail(symbol: str) -> str | None:
    """Generate thumbnail for first page of PDF. Returns relative path or None."""
    # Sanitize symbol for filename
    safe_name = symbol.replace("/", "_").replace(".", "_") + ".png"
    thumb_path = THUMBNAIL_DIR / safe_name
    
    # Skip if already exists
    if thumb_path.exists():
        return f"/thumbnails/{safe_name}"
    
    pdf_bytes = get_pdf_bytes(symbol)
    if not pdf_bytes:
        return None
    
    try:
        doc = pymupdf.open(stream=pdf_bytes, filetype="pdf")
        page = doc[0]
        
        # Calculate zoom to achieve target width
        zoom = THUMBNAIL_WIDTH / page.rect.width
        mat = pymupdf.Matrix(zoom, zoom)
        pix = page.get_pixmap(matrix=mat)
        pix.save(str(thumb_path))
        doc.close()
        
        return f"/thumbnails/{safe_name}"
    except Exception as e:
        print(f"  Failed to render {symbol}: {e}")
        return None


def add_thumbnails(input_path: Path, output_path: Path):
    """Add thumbnail paths to follow-up reports."""
    THUMBNAIL_DIR.mkdir(parents=True, exist_ok=True)
    
    with open(input_path) as f:
        data = json.load(f)
    
    results = data.get("results", [])
    
    # Collect all unique report symbols
    all_reports = []
    for r in results:
        for rep in r.get("followup_reports", []):
            all_reports.append(rep)
    
    print(f"Generating thumbnails for {len(all_reports)} reports...")
    
    success = 0
    for rep in tqdm(all_reports, desc="Thumbnails"):
        thumb = generate_thumbnail(rep["symbol"])
        rep["thumbnail"] = thumb
        if thumb:
            success += 1
    
    print(f"Generated {success}/{len(all_reports)} thumbnails")
    
    with open(output_path, 'w') as f:
        json.dump(data, f, indent=2, ensure_ascii=False)
    
    print(f"Saved to {output_path}")


if __name__ == "__main__":
    input_path = Path("data/pbi_combined_extractions.json")
    output_path = Path("data/pbi_combined_extractions.json")
    add_thumbnails(input_path, output_path)
