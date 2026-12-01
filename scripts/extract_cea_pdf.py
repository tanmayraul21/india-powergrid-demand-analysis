import calendar
import re
from pathlib import Path
import pandas as pd
import pdfplumber

ENERGY_DIR = Path("data/raw_pdfs/energy")
PEAK_DIR = Path("data/raw_pdfs/peak")
OUT_FILE = Path("data/processed/cea_multiyear_raw.csv")
OUT_FILE.parent.mkdir(parents=True, exist_ok=True)

# Canonical 42 entities: (entity_id, entity_name, entity_type, region, region_code, regex_pattern)
ENTITIES = [
    ("chandigarh", "Chandigarh", "state_ut", "Northern Region", "NR", r"chandigarh"),
    ("delhi", "Delhi", "state_ut", "Northern Region", "NR", r"\bdelhi\b"),
    ("haryana", "Haryana", "state_ut", "Northern Region", "NR", r"haryana"),
    ("himachal_pradesh", "Himachal Pradesh", "state_ut", "Northern Region", "NR", r"himachal\s+pradesh"),
    ("jk_ladakh", "J&K and Ladakh", "state_ut", "Northern Region", "NR", r"(j\s*&\s*k.*ladakh|jammu.*ladakh)"),
    ("punjab", "Punjab", "state_ut", "Northern Region", "NR", r"\bpunjab\b"),
    ("rajasthan", "Rajasthan", "state_ut", "Northern Region", "NR", r"rajasthan"),
    ("uttar_pradesh", "Uttar Pradesh", "state_ut", "Northern Region", "NR", r"uttar\s+pradesh"),
    ("uttarakhand", "Uttarakhand", "state_ut", "Northern Region", "NR", r"uttarakhand"),
    ("northern_region", "Northern Region", "region", "Northern Region", "NR", r"northern\s+region"),
    ("chhattisgarh", "Chhattisgarh", "state_ut", "Western Region", "WR", r"chhattisgarh"),
    ("gujarat", "Gujarat", "state_ut", "Western Region", "WR", r"gujarat"),
    ("madhya_pradesh", "Madhya Pradesh", "state_ut", "Western Region", "WR", r"madhya\s+pradesh"),
    ("maharashtra", "Maharashtra", "state_ut", "Western Region", "WR", r"maharashtra"),
    ("dnh_dd", "Dadra & Nagar Haveli and Daman & Diu", "state_ut", "Western Region", "WR", r"(dadra.*daman|dnh.*dd)"),
    ("goa", "Goa", "state_ut", "Western Region", "WR", r"\bgoa\b"),
    ("western_region", "Western Region", "region", "Western Region", "WR", r"western\s+region"),
    ("andhra_pradesh", "Andhra Pradesh", "state_ut", "Southern Region", "SR", r"andhra\s+pradesh"),
    ("telangana", "Telangana", "state_ut", "Southern Region", "SR", r"telangana"),
    ("karnataka", "Karnataka", "state_ut", "Southern Region", "SR", r"karnataka"),
    ("kerala", "Kerala", "state_ut", "Southern Region", "SR", r"kerala?m?"),
    ("tamil_nadu", "Tamil Nadu", "state_ut", "Southern Region", "SR", r"tamil\s+nadu"),
    ("puducherry", "Puducherry", "state_ut", "Southern Region", "SR", r"(puducherry|pondicherry)"),
    ("lakshadweep", "Lakshadweep", "state_ut", "Southern Region", "SR", r"lakshadweep"),
    ("southern_region", "Southern Region", "region", "Southern Region", "SR", r"southern\s+region"),
    ("bihar", "Bihar", "state_ut", "Eastern Region", "ER", r"\bbihar\b"),
    ("dvc", "DVC", "utility", "Eastern Region", "ER", r"\bdvc\b"),
    ("jharkhand", "Jharkhand", "state_ut", "Eastern Region", "ER", r"jharkhand"),
    ("odisha", "Odisha", "state_ut", "Eastern Region", "ER", r"(odisha|orissa)"),
    ("west_bengal", "West Bengal", "state_ut", "Eastern Region", "ER", r"west\s+bengal"),
    ("sikkim", "Sikkim", "state_ut", "Eastern Region", "ER", r"sikkim"),
    ("andaman_nicobar", "Andaman & Nicobar", "state_ut", "Eastern Region", "ER", r"andaman.*nicobar"),
    ("eastern_region", "Eastern Region", "region", "Eastern Region", "ER", r"(?<!north-)eastern\s+region"),
    ("arunachal_pradesh", "Arunachal Pradesh", "state_ut", "North-Eastern Region", "NER", r"arunachal\s+pradesh"),
    ("assam", "Assam", "state_ut", "North-Eastern Region", "NER", r"\bassam\b"),
    ("manipur", "Manipur", "state_ut", "North-Eastern Region", "NER", r"manipur"),
    ("meghalaya", "Meghalaya", "state_ut", "North-Eastern Region", "NER", r"meghalaya"),
    ("mizoram", "Mizoram", "state_ut", "North-Eastern Region", "NER", r"mizoram"),
    ("nagaland", "Nagaland", "state_ut", "North-Eastern Region", "NER", r"nagaland"),
    ("tripura", "Tripura", "state_ut", "North-Eastern Region", "NER", r"tripura"),
    ("north_eastern_region", "North-Eastern Region", "region", "North-Eastern Region", "NER", r"north[-\s]+eastern\s+region"),
    ("all_india", "All India", "all_india", "All India", "ALL", r"all\s+india"),
]

NUM_RE = re.compile(r"\d{1,3}(?:,\d{2,3})*(?:\.\d+)?|\d+(?:\.\d+)?")

def parse_number(token: str) -> float:
    return float(token.replace(",", ""))

def parse_cea_pdf(pdf_path: Path):
    """Extract (first_val, second_val) for the monthly columns of each entity."""
    results = {}
    with pdfplumber.open(pdf_path) as pdf:
        lines = []
        for page in pdf.pages:
            text = page.extract_text() or ""
            lines.extend(text.splitlines())

    for i, line in enumerate(lines):
        low = line.lower()
        for eid, ename, etype, reg, rcode, pat in ENTITIES:
            if eid in results:
                continue
            if re.search(pat, low):
                nums = NUM_RE.findall(line)
                if len(nums) < 2 and i + 1 < len(lines):
                    nums = NUM_RE.findall(lines[i + 1])
                if len(nums) >= 2:
                    v1, v2 = parse_number(nums[0]), parse_number(nums[1])
                    req_val, sup_val = max(v1, v2), min(v1, v2)
                    results[eid] = (req_val, sup_val)
    return results

energy_files = {p.stem: p for p in ENERGY_DIR.glob("*.pdf")}
peak_files = {p.stem: p for p in PEAK_DIR.glob("*.pdf")}
common_months = sorted(set(energy_files) & set(peak_files))

print(f"Energy PDFs: {len(energy_files)} | Peak PDFs: {len(peak_files)} | Matched pairs: {len(common_months)}")

if not common_months:
    print("Sample Energy stems:", sorted(energy_files)[:5])
    print("Sample Peak stems:", sorted(peak_files)[:5])
    raise SystemExit("No matching YYYY_MM.pdf pairs found. Check folder paths or run rename_pdfs.py with DRY_RUN = False.")

rows = []
for ym in common_months:
    year, month = map(int, ym.split("_"))
    days = calendar.monthrange(year, month)[1]
    e_data = parse_cea_pdf(energy_files[ym])
    p_data = parse_cea_pdf(peak_files[ym])

    for eid, ename, etype, reg, rcode, _ in ENTITIES:
        e_req, e_sup = e_data.get(eid, (None, None))
        p_dem, p_met = p_data.get(eid, (None, None))
        rows.append({
            "month_start": f"{year}-{month:02d}-01",
            "year": year,
            "month": month,
            "days_in_month": days,
            "entity_id": eid,
            "entity_name": ename,
            "entity_type": etype,
            "region": reg,
            "region_code": rcode,
            "energy_requirement_mu": e_req,
            "energy_supplied_mu": e_sup,
            "peak_demand_mw": p_dem,
            "peak_met_mw": p_met,
        })

raw_df = pd.DataFrame(rows)
raw_df.to_csv(OUT_FILE, index=False)

print(f"Exported {OUT_FILE}: {raw_df.shape[0]} rows x {raw_df.shape[1]} cols")
print("Null summary:\n", raw_df[["energy_requirement_mu", "energy_supplied_mu", "peak_demand_mw", "peak_met_mw"]].isna().sum())