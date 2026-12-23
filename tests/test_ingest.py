"""Tests for src/ingest.py, one for each file layout we have met.
 
Each test builds a tiny Excel file shaped like a real one, so the tests run in a second
and do not depend on the downloaded data.
"""
 
from datetime import datetime
from pathlib import Path
 
import openpyxl
import pytest
 
from src.ingest import find_data_sheet, load_all_lodgements, read_lodgement_file
 
HEADERS = ["Lodgement Date", "Postcode", "Dwelling Type", "Bedrooms", "Weekly Rent"]
 
 
def make_file(path: Path, data_sheet: str, title_rows: int, rows: list[list],
              legend_first: bool = False) -> Path:
    """Write a small lodgement file: title rows, the header row, data, and a legend sheet."""
    workbook = openpyxl.Workbook()
    data = workbook.active
    data.title = data_sheet
    for _ in range(title_rows):
        data.append(["NSW Fair Trading - Residential Rental Bond Lodgements"])
    data.append(HEADERS)
    for row in rows:
        data.append(row)
    legend = workbook.create_sheet("Definitions", 0 if legend_first else None)
    legend.append(["Column", "Definition"])
    legend.append(["Postcode", "Postcode of the rented premises address"])
    legend.append(["Bedrooms", "Number of bedrooms"])
    workbook.save(path)
    return path
 
 
ROWS = [
    [datetime(2026, 11, 18), 2000, "F", "0", "550"],
    [datetime(2026, 11, 23), 2150, "H", "3", "U"],
]
 
 
def test_reads_2026_layout(tmp_path):
    """Nov 2026: title row, blank row, headers on row 3, misspelled sheet name."""
    path = make_file(tmp_path / "lodgements_2026_11.xlsx", "Nov26 Rental Bond Lodgments", 2, ROWS)
    df = read_lodgement_file(path)
    assert list(df.columns) == ["lodgement_date", "postcode", "dwelling_type",
                                "bedrooms", "weekly_rent", "source_file"]
    assert len(df) == 2
    assert df.loc[1, "weekly_rent"] == "U"  # values are kept exactly as published
 
 
def test_reads_2024_layout(tmp_path):
    """Dec 2024: sheet name with a space and the correct spelling."""
    path = make_file(tmp_path / "lodgements_2024_12.xlsx", "Dec 24 Rental Bond Lodgements", 2, ROWS)
    assert len(read_lodgement_file(path)) == 2
 
 
def test_finds_headers_wherever_they_are(tmp_path):
    """A future file with an extra title row and the legend as the first sheet still loads."""
    path = make_file(tmp_path / "lodgements_2027_01.xlsx", "Data", 3, ROWS, legend_first=True)
    assert find_data_sheet(path) == ("Data", 3)
    assert len(read_lodgement_file(path)) == 2
 
 
def test_ignores_blank_rows_at_the_bottom(tmp_path):
    path = make_file(tmp_path / "lodgements_2026_10.xlsx", "Oct26", 2, ROWS + [[None] * 5])
    assert len(read_lodgement_file(path)) == 2
 
 
def test_fails_clearly_when_columns_are_missing(tmp_path):
    workbook = openpyxl.Workbook()
    workbook.active.append(["Something", "Else"])
    path = tmp_path / "lodgements_bad.xlsx"
    workbook.save(path)
    with pytest.raises(ValueError, match="No sheet"):
        find_data_sheet(path)
 
 
def test_combines_every_month(tmp_path):
    make_file(tmp_path / "lodgements_2026_10.xlsx", "Oct26", 2, ROWS)
    make_file(tmp_path / "lodgements_2026_11.xlsx", "Nov26", 2, ROWS[:1])
    combined = load_all_lodgements(tmp_path)
    assert len(combined) == 3
    assert combined["source_file"].value_counts().to_dict() == {
        "lodgements_2026_10.xlsx": 2, "lodgements_2026_11.xlsx": 1}
 