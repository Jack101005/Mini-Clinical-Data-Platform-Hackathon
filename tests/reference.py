import csv
import datetime as dt
from pathlib import Path


def _date(text: str):
    try:
        return dt.date.fromisoformat(text.strip()[:10])
    except ValueError:
        return None


def _plus_years(d: dt.date, years: int) -> dt.date:
    try:
        return d.replace(year=d.year + years)
    except ValueError:
        return d.replace(year=d.year + years, day=28)


def _rows(folder: Path, name: str):
    with open(folder / f"{name}.csv", newline="", encoding="utf-8-sig") as f:
        yield from csv.DictReader(f)


def research_count(folder) -> int:
    folder = Path(folder)
    births = {}
    for r in _rows(folder, "patients"):
        b = _date(r["BIRTHDATE"])
        if r["Id"] and b and r["Id"] not in births:
            births[r["Id"]] = b
    first = {}
    for r in _rows(folder, "medications"):
        d = _date(r["START"])
        if r["PATIENT"] in births and d and "metformin" in r["DESCRIPTION"].lower():
            first[r["PATIENT"]] = min(d, first.get(r["PATIENT"], d))
    diabetic = {r["PATIENT"] for r in _rows(folder, "conditions") if r["CODE"] == "44054006"}
    hit = set()
    for r in _rows(folder, "observations"):
        p = r["PATIENT"]
        if r["CODE"] != "4548-4" or p not in first:
            continue
        d = _date(r["DATE"])
        try:
            v = float(r["VALUE"])
        except ValueError:
            continue
        if r["UNITS"].strip() == "mmol/mol":
            v = round(v / 10.929 + 2.15, 4)
        if d and d > first[p] and v > 5.7:
            hit.add(p)
    return sum(1 for p in hit if p in diabetic and first[p] >= _plus_years(births[p], 18))
