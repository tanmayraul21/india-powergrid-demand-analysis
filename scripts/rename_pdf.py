import re
from pathlib import Path
import pdfplumber

# If rename_pdf.py is in <project_root>/scripts/rename_pdf.py:
BASE_DIR = Path(__file__).resolve().parent.parent

energy_dir = BASE_DIR / "data" / "raw_pdfs" / "energy"
peak_dir = BASE_DIR / "data" / "raw_pdfs" / "peak"

# Set to False to apply renames to disk
DRY_RUN = False

FOLDERS = [
    energy_dir,
    peak_dir,
]

MONTH_MAP = {
    "jan": 1, "january": 1,
    "feb": 2, "february": 2,
    "mar": 3, "march": 3,
    "apr": 4, "april": 4,
    "may": 5,
    "jun": 6, "june": 6,
    "jul": 7, "july": 7,
    "aug": 8, "august": 8,
    "sep": 9, "sept": 9, "september": 9,
    "oct": 10, "october": 10,
    "nov": 11, "november": 11,
    "dec": 12, "december": 12,
}

DATE_PATTERN = re.compile(
    r"\b(January|February|March|April|May|June|July|August|September|October|November|December|"
    r"Jan|Feb|Mar|Apr|Jun|Jul|Aug|Sept|Sep|Oct|Nov|Dec)\.?\s*[-,/']?\s*(20\d{2}|\d{2})\b",
    re.IGNORECASE,
)


def normalize_year(year_str: str) -> int:
    yr = int(year_str)
    return yr if yr >= 2000 else 2000 + yr


def detect_year_month(pdf_path: Path):
    with pdfplumber.open(pdf_path) as pdf:
        header_text = (pdf.pages[0].extract_text() or "")[:1500]
    matches = DATE_PATTERN.findall(header_text)
    if not matches:
        return None
    parsed = [(normalize_year(year), MONTH_MAP[m.lower()]) for m, year in matches]
    # Report month is typically the latest date in the header
    return max(parsed)


for folder in FOLDERS:
    if not folder.exists():
        print(f"Folder not found: {folder}")
        continue

    print(f"\n=== Processing {folder} (DRY_RUN={DRY_RUN}) ===")
    skipped = []

    for pdf_file in sorted(folder.glob("*.pdf")):
        ym = detect_year_month(pdf_file)
        if not ym:
            skipped.append(pdf_file.name)
            continue

        new_name = f"{ym[0]}_{ym[1]:02d}.pdf"
        target = folder / new_name

        if pdf_file.name == new_name:
            continue
        if target.exists():
            print(f"[CONFLICT] {pdf_file.name} -> {new_name} already exists (skipped)")
            continue

        print(f"{pdf_file.name}  -->  {new_name}")
        if not DRY_RUN:
            pdf_file.rename(target)

    if skipped:
        print(f"Could not auto-detect date (possibly scanned PDF): {skipped}")