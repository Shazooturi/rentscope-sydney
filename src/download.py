"""Download NSW Fair Trading monthly rental bond lodgement files into data/raw.
 
Source:  https://www.nsw.gov.au/housing-and-construction/rental-forms-surveys-and-data/rental-bond-data
Licence: Creative Commons Attribution, NSW Fair Trading.
Run from the project folder:  python src/download.py
"""
 
import re
import time
from datetime import date
from pathlib import Path
from urllib.parse import urljoin
 
import httpx
from bs4 import BeautifulSoup
 
PAGE_URL = "https://www.nsw.gov.au/housing-and-construction/rental-forms-surveys-and-data/rental-bond-data"
RAW_DIR = Path(__file__).resolve().parent.parent / "data" / "raw"
 
# The months we want, inclusive. Change these two lines to get more or fewer months.
FIRST_MONTH = date(2024, 12, 1)
LAST_MONTH = date(2026, 11, 1)
 
MONTH_NUMBERS = {
    "january": 1, "february": 2, "march": 3, "april": 4, "may": 5, "june": 6,
    "july": 7, "august": 8, "september": 9, "october": 10, "november": 11, "december": 12,
}
# Matches link text like "Rental bond lodgement data - November 2026 (XLSX 638.88KB)"
LINK_TEXT = re.compile(r"lodgement data\s*-?\s*([a-z]+)\s+(\d{4})", re.IGNORECASE)
 
 
def months_between(first: date, last: date) -> list[date]:
    """Every first-of-month date from first to last, inclusive."""
    months = []
    current = first
    while current <= last:
        months.append(current)
        next_month = current.month % 12 + 1
        current = date(current.year + (current.month == 12), next_month, 1)
    return months
 
 
def find_monthly_links(html: str, base_url: str) -> dict[date, str]:
    """Return {month: file URL} for every monthly lodgement .xlsx link on the page."""
    soup = BeautifulSoup(html, "html.parser")
    links = {}
    for anchor in soup.find_all("a", href=True):
        if not anchor["href"].lower().endswith(".xlsx"):
            continue
        match = LINK_TEXT.search(anchor.get_text(" ", strip=True))
        if match is None:
            continue
        month_name, year = match.group(1).lower(), int(match.group(2))
        if month_name in MONTH_NUMBERS:
            links[date(year, MONTH_NUMBERS[month_name], 1)] = urljoin(base_url, anchor["href"])
    return links
 
 
def main() -> None:
    RAW_DIR.mkdir(parents=True, exist_ok=True)
    wanted = months_between(FIRST_MONTH, LAST_MONTH)
    headers = {"User-Agent": "RentScope-Sydney data download (student portfolio project)"}
 
    with httpx.Client(headers=headers, follow_redirects=True, timeout=60) as client:
        page = client.get(PAGE_URL)
        page.raise_for_status()
        links = find_monthly_links(page.text, PAGE_URL)
        print(f"Found {len(links)} monthly files on the page. Wanted: {len(wanted)} "
              f"({FIRST_MONTH:%b %Y} to {LAST_MONTH:%b %Y}).")
 
        missing = [month for month in wanted if month not in links]
        for month in wanted:
            if month in missing:
                continue
            target = RAW_DIR / f"lodgements_{month:%Y_%m}.xlsx"
            if target.exists():
                print(f"  skip   {target.name} (already downloaded)")
                continue
            response = client.get(links[month])
            response.raise_for_status()
            target.write_bytes(response.content)
            print(f"  saved  {target.name} ({len(response.content) / 1024:.0f} KB)")
            time.sleep(1)  # pause between files to be polite to the government server
 
    if missing:
        print("WARNING: no link found for:", ", ".join(f"{m:%b %Y}" for m in missing))
    else:
        print(f"Done: all {len(wanted)} months are in {RAW_DIR}")
 
 
if __name__ == "__main__":
    main()
 