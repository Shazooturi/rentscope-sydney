"""Tests for src/postcodes.py: the distance formula and the postcode table."""
 
import pandas as pd
import pytest
 
from src.postcodes import CBD_LAT, CBD_LON, build_postcodes, km_between
 
 
def locality(postcode, name, lat, lon, kind="Delivery Area", state="NSW"):
    """One row shaped like the source file (every value is text)."""
    return {"postcode": str(postcode), "locality": name, "state": state, "type": kind,
            "Lat_precise": str(lat), "Long_precise": str(lon)}
 
 
def test_distance_from_a_point_to_itself_is_zero():
    assert km_between(CBD_LAT, CBD_LON, CBD_LAT, CBD_LON) == 0
 
 
def test_distance_sydney_to_melbourne_is_about_714_km():
    # Known straight-line distance between the two CBDs is about 714 km.
    assert km_between(-33.8675, 151.2070, -37.8136, 144.9631) == pytest.approx(714, abs=5)
 
 
def test_one_row_per_postcode_with_sorted_suburb_names():
    source = pd.DataFrame([
        locality(2026, "BONDI", -33.89, 151.27),
        locality(2026, "BONDI BEACH", -33.89, 151.28),
        locality(2026, "BEN BUCKLER", -33.89, 151.28),
    ])
    table = build_postcodes(source)
    assert len(table) == 1
    assert table.loc[0, "suburbs"] == "Ben Buckler, Bondi, Bondi Beach"
 
 
def test_only_nsw_postcodes_2000_to_2999_are_kept():
    source = pd.DataFrame([
        locality(2000, "SYDNEY", -33.87, 151.21),
        locality(3000, "MELBOURNE", -37.81, 144.96, state="VIC"),
        locality(2600, "CANBERRA", -35.28, 149.13, state="ACT"),
    ])
    assert build_postcodes(source)["postcode"].tolist() == [2000]
 
 
def test_po_boxes_are_ignored_when_a_postcode_has_real_suburbs():
    source = pd.DataFrame([
        locality(2150, "PARRAMATTA", -33.82, 151.00),
        locality(2150, "PARRAMATTA PO BOXES", -33.0, 150.0, kind="Post Office Boxes"),
    ])
    row = build_postcodes(source).iloc[0]
    assert row["suburbs"] == "Parramatta"
    assert row["lat"] == pytest.approx(-33.82)
 
 
def test_coordinates_outside_nsw_are_dropped_not_trusted():
    source = pd.DataFrame([
        locality(2000, "SYDNEY", -33.87, 151.21),
        locality(2000, "BAD POINT", 0, 0),
    ])
    row = build_postcodes(source).iloc[0]
    assert row["lat"] == pytest.approx(-33.87)
    assert row["km_to_cbd"] < 1
 