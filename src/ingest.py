"""Read the monthly NSW rental bond lodgement Excel files into one pandas table.
 
This step only reads and combines. It changes no values: converting types and removing
bad rows happens in clean.py, so every cleaning decision lives in one place.
Run from the project folder:  python src/ingest.py
"""
 
from pathlib import Path
 
import pandas as pd
 
RAW_DIR = Path(__file__).resolve().parent.parent / "data" / "raw"
 
# Column names in the government files -> the names we use in code and SQL.
COLUMN_NAMES = {
    "Lodgement Date": "lodgement_date",
    "Postcode": "postcode",
    "Dwelling Type": "dwelling_type",
    "Bedrooms": "bedrooms",
    "Weekly Rent": "weekly_rent",
}
HEADER_SEARCH_ROWS = 10  # how far down each sheet to look for the header row
 
 
def find_data_sheet(path: Path) -> tuple[str, int]:
    """Return (sheet name, header row index) of the sheet that holds the lodgements.
 
    Sheet names change from month to month and are sometimes misspelled, so we never
    use them. We pick the sheet whose first rows contain every expected column name.
    """
    sheets = pd.read_excel(path, sheet_name=None, header=None, nrows=HEADER_SEARCH_ROWS, dtype=str)
    for sheet_name, top in sheets.items():
        for row_index, row in top.iterrows():
            cells = {str(cell).strip() for cell in row.dropna()}
            if set(COLUMN_NAMES) <= cells:
                return str(sheet_name), int(row_index)
    raise ValueError(f"No sheet in {path.name} has the columns {list(COLUMN_NAMES)}")
 
 
def read_lodgement_file(path: Path) -> pd.DataFrame:
    """Read one monthly file, keeping every value as text exactly as published."""
    sheet_name, header_row = find_data_sheet(path)
    df = pd.read_excel(path, sheet_name=sheet_name, header=header_row, dtype=str)
    df.columns = [str(column).strip() for column in df.columns]
    df = df[list(COLUMN_NAMES)].rename(columns=COLUMN_NAMES)
    df = df.dropna(how="all")  # drop fully blank rows, e.g. at the bottom of a sheet
    df["source_file"] = path.name
    return df.reset_index(drop=True)
 
 
def load_all_lodgements(raw_dir: Path = RAW_DIR) -> pd.DataFrame:
    """Read every lodgements_*.xlsx file in raw_dir and stack them into one table."""
    paths = sorted(raw_dir.glob("lodgements_*.xlsx"))
    if not paths:
        raise FileNotFoundError(f"No lodgements_*.xlsx files in {raw_dir}. Run src/download.py first.")
    return pd.concat([read_lodgement_file(path) for path in paths], ignore_index=True)
 
 
if __name__ == "__main__":
    combined = load_all_lodgements()
    print(f"Loaded {len(combined):,} rows from {combined['source_file'].nunique()} files.\n")
    print(combined.groupby("source_file").size().to_string())
 