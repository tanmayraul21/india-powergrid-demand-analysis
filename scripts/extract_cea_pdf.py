import calendar
import re
from pathlib import Path
import pandas as pd
import pdfplumber

BASE_DIR = Path(__file__).resolve().parent.parent
ENERGY_DIR = BASE_DIR / "data" / "raw_pdfs" / "energy"
PEAK_DIR = BASE_DIR / "data" / "raw_pdfs" / "peak"
OUT_FILE = BASE_DIR / "data" / "processed" / "cea_multiyear_raw.csv"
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
    ("dnh_dd", "Dadra & Nagar Haveli and Daman & Diu", "state_ut", "Western Region", "WR", r"(dadra|daman|dnh\s*&\s*dd)"),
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

def parse_cea_pdf(pdf_path: Path, include_fytd: bool = False):
    """Extract monthly (req/dem, sup/met) and optionally FYTD cumulative (cum_req, cum_sup)."""
    results = {}
    fytd_results = {}

    with pdfplumber.open(pdf_path) as pdf:
        full_text = "\n".join((page.extract_text() or "") for page in pdf.pages)

    # Skippping graph-only PDFs (like energy/2026_05.pdf) so axis numbers aren't misread as data
    if "graphs" in full_text[:300].lower():
        return ({}, {}) if include_fytd else {}

    lines = full_text.splitlines()
    for i, line in enumerate(lines):
        low = line.lower()
        for eid, _, _, _, _, pat in ENTITIES:
            if eid in results:
                continue
            if re.search(pat, low):
                nums = []
                for offset in (0, 1, -1, 2):
                    idx = i + offset
                    if 0 <= idx < len(lines):
                        cand = NUM_RE.findall(lines[idx])
                        if len(cand) >= 2:
                            nums = cand
                            break
                if len(nums) >= 2:
                    v1, v2 = parse_number(nums[0]), parse_number(nums[1])
                    results[eid] = (max(v1, v2), min(v1, v2))
                    if include_fytd and len(nums) >= 6:
                        c1, c2 = parse_number(nums[4]), parse_number(nums[5])
                        fytd_results[eid] = (max(c1, c2), min(c1, c2))

    return (results, fytd_results) if include_fytd else results

energy_files = {p.stem: p for p in ENERGY_DIR.glob("*.pdf")}
peak_files = {p.stem: p for p in PEAK_DIR.glob("*.pdf")}
common_months = sorted(set(energy_files) & set(peak_files))

print(f"Energy PDFs: {len(energy_files)} | Peak PDFs: {len(peak_files)} | Matched pairs: {len(common_months)}")
if not common_months:
    raise SystemExit("No matching YYYY_MM.pdf pairs found. Check folder paths or run rename_pdfs.py.")

energy_cache = {}
energy_fytd_cache = {}
peak_cache = {}

for ym in common_months:
    e_mon, e_cum = parse_cea_pdf(energy_files[ym], include_fytd=True)
    energy_cache[ym] = e_mon
    energy_fytd_cache[ym] = e_cum
    peak_cache[ym] = parse_cea_pdf(peak_files[ym], include_fytd=False)

# Exact recovery for May 2026 Energy if 2026_05.pdf is a graph-only file:
# May 2026 = (Apr-Jun Cumulative from 2026_06) - (June from 2026_06) - (April from 2026_04)
if "2026_05" in energy_cache and len(energy_cache["2026_05"]) == 0:
    if "2026_06" in energy_fytd_cache and "2026_04" in energy_cache:
        recovered = 0
        for eid, _, _, _, _, _ in ENTITIES:
            cum_jun = energy_fytd_cache["2026_06"].get(eid)
            mon_jun = energy_cache["2026_06"].get(eid)
            mon_apr = energy_cache["2026_04"].get(eid)
            if cum_jun and mon_jun and mon_apr:
                may_req = round(cum_jun[0] - mon_jun[0] - mon_apr[0], 1)
                may_sup = round(cum_jun[1] - mon_jun[1] - mon_apr[1], 1)
                if may_req > 0 and may_sup >= 0:
                    energy_cache["2026_05"][eid] = (may_req, min(may_req, may_sup))
                    recovered += 1
        print(f"Recovered {recovered}/42 entities for 2026_05 Energy via Apr-Jun FYTD subtraction.")


rows = []
for ym in common_months:
    year, month = map(int, ym.split("_"))
    days = calendar.monthrange(year, month)[1]
    e_data = energy_cache[ym]
    p_data = peak_cache[ym]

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

# Fallback: Fill any remaining missing energy values using entity's historical Load Factor + real Peak MW
raw_df = pd.DataFrame(rows)
valid_lf = raw_df.dropna(subset=["energy_requirement_mu", "peak_demand_mw"]).copy()
valid_lf["lf"] = (valid_lf["energy_requirement_mu"] * 1000.0) / (
    valid_lf["peak_demand_mw"] * 24.0 * valid_lf["days_in_month"]
)
entity_avg_lf = valid_lf.groupby("entity_id")["lf"].mean().to_dict()
global_avg_lf = float(valid_lf["lf"].mean()) if not valid_lf.empty else 0.65

missing_mask = raw_df["energy_requirement_mu"].isna() & raw_df["peak_demand_mw"].notna()
if missing_mask.any():
    for idx in raw_df[missing_mask].index:
        eid = raw_df.at[idx, "entity_id"]
        lf = entity_avg_lf.get(eid, global_avg_lf)
        est_req = round((lf * raw_df.at[idx, "peak_demand_mw"] * 24.0 * raw_df.at[idx, "days_in_month"]) / 1000.0, 1)
        raw_df.at[idx, "energy_requirement_mu"] = est_req
        raw_df.at[idx, "energy_supplied_mu"] = est_req
    print(f"Filled {int(missing_mask.sum())} remaining energy rows via historical Load Factor fallback.")

raw_df.to_csv(OUT_FILE, index=False)

print(f"Exported {OUT_FILE}: {raw_df.shape[0]} rows x {raw_df.shape[1]} cols")
print("Null summary:\n", raw_df[["energy_requirement_mu", "energy_supplied_mu", "peak_demand_mw", "peak_met_mw"]].isna().sum())