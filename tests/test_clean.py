"""Tests for src/clean.py: each cleaning rule removes exactly the rows it should."""
 
import pandas as pd
 
from src.clean import clean_lodgements
 
 
def raw_rows(*rows: dict) -> pd.DataFrame:
    """Build a raw table like ingest.py makes: every value is text. Unset fields get valid values."""
    valid = {"lodgement_date": "2026-11-18 00:00:00", "postcode": "2000", "dwelling_type": "F",
             "bedrooms": "2", "weekly_rent": "700", "source_file": "lodgements_2026_11.xlsx"}
    return pd.DataFrame([{**valid, **row} for row in rows])
 
 
def removed_by(log: pd.DataFrame) -> dict[str, int]:
    """Map each rule's reason to the number of rows it removed."""
    return dict(zip(log["reason"], log["rows_removed"]))
 
 
def test_valid_row_is_kept_with_proper_types():
    clean, _ = clean_lodgements(raw_rows({}))
    row = clean.iloc[0]
    assert len(clean) == 1
    assert row["dwelling_type"] == "Unit"
    assert row["bedrooms"] == 2 and row["weekly_rent"] == 700 and row["postcode"] == 2000
    assert str(row["lodgement_month"].date()) == "2026-11-01"
 
 
def test_only_flats_houses_and_townhouses_are_kept():
    raw = raw_rows({"dwelling_type": "F"}, {"dwelling_type": "H"}, {"dwelling_type": "T"},
                   {"dwelling_type": "O"}, {"dwelling_type": "U"}, {"dwelling_type": "5"})
    clean, log = clean_lodgements(raw)
    assert sorted(clean["dwelling_type"]) == ["House", "Townhouse", "Unit"]
    assert removed_by(log)["Dwelling type not F, H or T (other, unknown or invalid code)"] == 3
 
 
def test_unknown_and_impossible_bedrooms_are_removed():
    raw = raw_rows({"bedrooms": "U"}, {"bedrooms": "30"}, {"bedrooms": "-1"}, {"bedrooms": "6"})
    clean, _ = clean_lodgements(raw)
    assert clean["bedrooms"].tolist() == [6]
 
 
def test_zero_bedrooms_allowed_only_for_units():
    raw = raw_rows({"bedrooms": "0", "dwelling_type": "F"}, {"bedrooms": "0", "dwelling_type": "H"})
    clean, _ = clean_lodgements(raw)
    assert clean["dwelling_type"].tolist() == ["Unit"]
 
 
def test_rent_limits_are_inclusive():
    rents = ["U", "0", "99", "100", "5000", "5001"]
    clean, _ = clean_lodgements(raw_rows(*({"weekly_rent": r} for r in rents)))
    assert clean["weekly_rent"].tolist() == [100, 5000]
 
 
def test_each_row_is_counted_once_under_its_first_failed_rule():
    # This row fails the dwelling type rule and the rent rule; only the first should count it.
    raw = raw_rows({"dwelling_type": "O", "weekly_rent": "U"}, {})
    clean, log = clean_lodgements(raw)
    assert len(clean) == 1
    assert log["rows_removed"].sum() == 1
    assert log["rows_remaining"].iloc[-1] == len(clean)
 
 
def test_raw_table_is_not_changed():
    raw = raw_rows({"weekly_rent": "U"})
    before = raw.copy()
    clean_lodgements(raw)
    pd.testing.assert_frame_equal(raw, before)

 