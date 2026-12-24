"""Build a postcodes table: suburb names, a map point and km to the Sydney CBD.
 
Source: the community-maintained Australian postcodes file by Matthew Proctor
(github.com/matthewproctor/australianpostcodes). It has one row per locality
(suburb) with its latitude and longitude. We only use its names and coordinates:
its region columns were checked and are wrong for many towns, so the Greater
Sydney flag will come from the official ABS files instead.
 
Run from the project folder:  python -m src.postcodes
"""
 
from math import asin, cos, radians, sin, sqrt
from pathlib import Path
 
import httpx
import pandas as pd
 
ROOT = Path(__file__).resolve().parent.parent
SOURCE_URL = ("https://raw.githubusercontent.com/matthewproctor/"
              "australianpostcodes/master/australian_postcodes.csv")
SOURCE_PATH = ROOT / "data" / "raw" / "australian_postcodes.csv"
POSTCODES_PATH = ROOT / "data" / "processed" / "postcodes.parquet"
CLEAN_PATH = ROOT / "data" / "processed" / "lodgements_clean.parquet"
 
# The Sydney GPO in Martin Place: the usual "Sydney CBD" point for distances.
CBD_LAT, CBD_LON = -33.8675, 151.2070
EARTH_RADIUS_KM = 6371.0
# A box around NSW, to catch coordinates that are obviously wrong.
NSW_LAT, NSW_LON = (-37.6, -28.1), (140.9, 153.7)
 
 
def km_between(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Straight-line distance in km between two points on Earth (haversine formula)."""
    lat1, lon1, lat2, lon2 = map(radians, (lat1, lon1, lat2, lon2))
    a = sin((lat2 - lat1) / 2) ** 2 + cos(lat1) * cos(lat2) * sin((lon2 - lon1) / 2) ** 2
    return 2 * EARTH_RADIUS_KM * asin(sqrt(a))
 
 
def download_source(path: Path = SOURCE_PATH) -> Path:
    """Download the postcodes file once; later runs reuse the saved copy."""
    if path.exists():
        return path
    path.parent.mkdir(parents=True, exist_ok=True)
    response = httpx.get(SOURCE_URL, timeout=60, follow_redirects=True)
    response.raise_for_status()
    path.write_bytes(response.content)
    return path
 
 
def build_postcodes(source: pd.DataFrame) -> pd.DataFrame:
    """One row per NSW postcode (2000-2999), from the source's one row per locality."""
    nsw = source[source["state"] == "NSW"].copy()
    nsw["postcode"] = pd.to_numeric(nsw["postcode"], errors="coerce")
    nsw = nsw[nsw["postcode"].between(2000, 2999)]
    nsw["lat"] = pd.to_numeric(nsw["Lat_precise"], errors="coerce")
    nsw["lon"] = pd.to_numeric(nsw["Long_precise"], errors="coerce")
    inside_nsw = nsw["lat"].between(*NSW_LAT) & nsw["lon"].between(*NSW_LON)
    nsw.loc[~inside_nsw, ["lat", "lon"]] = None
 
    # Use delivery areas (real suburbs), not PO boxes or big mail receivers,
    # unless a postcode has nothing else.
    nsw["is_suburb"] = nsw["type"] == "Delivery Area"
    has_suburb = nsw.groupby("postcode")["is_suburb"].transform("any")
    places = nsw[nsw["is_suburb"] | ~has_suburb]
 
    postcodes = places.groupby("postcode").agg(
        suburbs=("locality", lambda names: ", ".join(sorted(names.str.title().unique()))),
        lat=("lat", "median"),  # median: one badly placed suburb cannot drag the point
        lon=("lon", "median"),
    ).reset_index()
    postcodes["postcode"] = postcodes["postcode"].astype("int64")
    postcodes["km_to_cbd"] = [
        round(km_between(lat, lon, CBD_LAT, CBD_LON), 1)
        for lat, lon in zip(postcodes["lat"], postcodes["lon"])
    ]
    return postcodes
 
 
def main() -> None:
    source = pd.read_csv(download_source(), dtype=str)
    postcodes = build_postcodes(source)
    POSTCODES_PATH.parent.mkdir(parents=True, exist_ok=True)
    postcodes.to_parquet(POSTCODES_PATH, index=False)
 
    print(f"{len(postcodes):,} NSW postcodes, {postcodes['lat'].isna().sum()} without a map point\n")
    examples = [2000, 2026, 2150, 2170, 2750, 2300, 2500]
    print(postcodes[postcodes["postcode"].isin(examples)]
          .assign(suburbs=lambda t: t["suburbs"].str.slice(0, 40)).to_string(index=False))
 
    # How many clean lodgements find their postcode in the new table?
    lodgements = pd.read_parquet(CLEAN_PATH, columns=["postcode"])
    matched = lodgements["postcode"].isin(postcodes["postcode"])
    print(f"\nLodgements with a known postcode: {matched.sum():,} of {len(lodgements):,} ({matched.mean():.1%})")
    print(f"Saved {POSTCODES_PATH.relative_to(ROOT)}")
 
 
if __name__ == "__main__":
    main()
 