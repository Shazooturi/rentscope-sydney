"""Clean the combined lodgements table: real types, homes only, no impossible values.
 
Each rule removes rows for one stated reason, and every removal is counted, so the README
can say exactly what was removed and why.
 
Run from the project folder:  python -m src.clean
"""
 
from pathlib import Path
 
import pandas as pd
 
from src.ingest import load_all_lodgements
 
ROOT = Path(__file__).resolve().parent.parent
CLEAN_PATH = ROOT / "data" / "processed" / "lodgements_clean.parquet"
LOG_PATH = ROOT / "reports" / "cleaning_log.csv"
 
# Codes from the legend that are homes, and the labels we use instead.
DWELLING_TYPES = {"F": "Unit", "H": "House", "T": "Townhouse"}
MIN_BEDROOMS, MAX_BEDROOMS = 0, 6
MIN_RENT, MAX_RENT = 100, 5000  # dollars per week
MIN_POSTCODE, MAX_POSTCODE = 2000, 2999  # NSW residential postcodes
 
 
def clean_lodgements(raw: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Return (clean table, removal log). The raw table is not changed."""
    df = raw.copy()
    df["dwelling_type"] = df["dwelling_type"].str.strip().str.upper()
    df["lodgement_date"] = pd.to_datetime(df["lodgement_date"], format="ISO8601", errors="coerce")
    for column in ["postcode", "bedrooms", "weekly_rent"]:
        df[column] = pd.to_numeric(df[column], errors="coerce")  # "U" and other text -> NaN
 
    # Rules run in this order. A row is counted under the first rule it fails.
    rules = [
        ("Lodgement date missing or unreadable",
         df["lodgement_date"].notna()),
        (f"Postcode missing or outside {MIN_POSTCODE}-{MAX_POSTCODE}",
         df["postcode"].between(MIN_POSTCODE, MAX_POSTCODE)),
        ("Dwelling type not F, H or T (other, unknown or invalid code)",
         df["dwelling_type"].isin(DWELLING_TYPES)),
        (f"Bedrooms unknown or not a whole number from {MIN_BEDROOMS} to {MAX_BEDROOMS}",
         df["bedrooms"].between(MIN_BEDROOMS, MAX_BEDROOMS) & (df["bedrooms"] % 1 == 0)),
        ("0 bedrooms but not a unit (studios are units)",
         (df["bedrooms"] > 0) | (df["dwelling_type"] == "F")),
        (f"Weekly rent unknown or outside ${MIN_RENT}-${MAX_RENT:,}",
         df["weekly_rent"].between(MIN_RENT, MAX_RENT)),
    ]
 
    keep = pd.Series(True, index=df.index)
    log = [{"step": 0, "reason": "Raw rows loaded", "rows_removed": 0, "rows_remaining": len(df)}]
    for step, (reason, passes) in enumerate(rules, start=1):
        removed = keep & ~passes
        keep &= passes
        log.append({"step": step, "reason": reason,
                    "rows_removed": int(removed.sum()), "rows_remaining": int(keep.sum())})
 
    clean = df[keep].copy()
    clean["postcode"] = clean["postcode"].astype("int64")
    clean["bedrooms"] = clean["bedrooms"].astype("int64")
    clean["weekly_rent"] = clean["weekly_rent"].round().astype("int64")  # whole dollars
    clean["dwelling_type"] = clean["dwelling_type"].map(DWELLING_TYPES)
    clean["lodgement_month"] = clean["lodgement_date"].dt.to_period("M").dt.to_timestamp()
 
    columns = ["lodgement_date", "lodgement_month", "postcode", "dwelling_type",
               "bedrooms", "weekly_rent", "source_file"]
    return clean[columns].reset_index(drop=True), pd.DataFrame(log)
 
 
def main() -> None:
    raw = load_all_lodgements()
    clean, log = clean_lodgements(raw)
 
    CLEAN_PATH.parent.mkdir(parents=True, exist_ok=True)
    LOG_PATH.parent.mkdir(parents=True, exist_ok=True)
    clean.to_parquet(CLEAN_PATH, index=False)
    log.to_csv(LOG_PATH, index=False)
 
    print(log.to_string(index=False))
    kept = len(clean) / len(raw)
    print(f"\nKept {len(clean):,} of {len(raw):,} rows ({kept:.1%}).")
    print(f"Saved {CLEAN_PATH.relative_to(ROOT)} and {LOG_PATH.relative_to(ROOT)}")
 
 
if __name__ == "__main__":
    main()
 