"""Geocoding without keys, with precision recorded honestly.

1. US Census Geocoder (geocoding.geo.census.gov, public domain, no key): street address -> point.
   Precision "street" (an interpolated address point).
2. Fallback: Census Gazetteer place internal point for the stated city/town/CDP.
   Precision "municipality", marked approximate (hollow dot on the map).
Results are cached in data/sources/census_geocoder/cache.json so rebuilds don't re-query.
"""

from __future__ import annotations

import csv
import io
import json
import re
import zipfile
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

from tracker import net
from tracker.config import DATA, RAW

CACHE = DATA / "sources" / "census_geocoder" / "cache.json"
GEOCODER = "https://geocoding.geo.census.gov/geocoder/geographies/onelineaddress"
COORDS = "https://geocoding.geo.census.gov/geocoder/geographies/coordinates"
GAZ_URL = "https://www2.census.gov/geo/docs/maps-data/data/gazetteer/2025_Gazetteer/2025_Gaz_place_national.zip"
GAZ_ZIP = RAW / "census" / "2025_Gaz_place_national.zip"

USPS = {
    "AL": "01", "AK": "02", "AZ": "04", "AR": "05", "CA": "06", "CO": "08", "CT": "09", "DE": "10", "DC": "11",
    "FL": "12", "GA": "13", "HI": "15", "ID": "16", "IL": "17", "IN": "18", "IA": "19", "KS": "20", "KY": "21",
    "LA": "22", "ME": "23", "MD": "24", "MA": "25", "MI": "26", "MN": "27", "MS": "28", "MO": "29", "MT": "30",
    "NE": "31", "NV": "32", "NH": "33", "NJ": "34", "NM": "35", "NY": "36", "NC": "37", "ND": "38", "OH": "39",
    "OK": "40", "OR": "41", "PA": "42", "RI": "44", "SC": "45", "SD": "46", "TN": "47", "TX": "48", "UT": "49",
    "VT": "50", "VA": "51", "WA": "53", "WV": "54", "WI": "55", "WY": "56",
}
FIPS_TO_USPS = {v: k for k, v in USPS.items()}
STATE_NAMES = {
    "alabama": "AL", "alaska": "AK", "arizona": "AZ", "arkansas": "AR", "california": "CA", "colorado": "CO",
    "connecticut": "CT", "delaware": "DE", "district of columbia": "DC", "florida": "FL", "georgia": "GA",
    "hawaii": "HI", "idaho": "ID", "illinois": "IL", "indiana": "IN", "iowa": "IA", "kansas": "KS",
    "kentucky": "KY", "louisiana": "LA", "maine": "ME", "maryland": "MD", "massachusetts": "MA",
    "michigan": "MI", "minnesota": "MN", "mississippi": "MS", "missouri": "MO", "montana": "MT",
    "nebraska": "NE", "nevada": "NV", "new hampshire": "NH", "new jersey": "NJ", "new mexico": "NM",
    "new york": "NY", "north carolina": "NC", "north dakota": "ND", "ohio": "OH", "oklahoma": "OK",
    "oregon": "OR", "pennsylvania": "PA", "rhode island": "RI", "south carolina": "SC", "south dakota": "SD",
    "tennessee": "TN", "texas": "TX", "utah": "UT", "vermont": "VT", "virginia": "VA", "washington": "WA",
    "west virginia": "WV", "wisconsin": "WI", "wyoming": "WY",
}

SOURCE_GEOCODER = "src-census-geocoder"
SOURCE_GAZETTEER = "src-census-gazetteer-2025-places"


@dataclass
class GeoResult:
    lat: float
    lon: float
    precision: str            # "street" | "municipality"
    approximate: bool
    state: str | None
    county: str | None
    county_fips: str | None
    municipality: str | None
    matched: str | None
    source_id: str


def _load_cache() -> dict:
    return json.loads(CACHE.read_text(encoding="utf-8")) if CACHE.exists() else {}


def _save_cache(c: dict) -> None:
    CACHE.parent.mkdir(parents=True, exist_ok=True)
    CACHE.write_text(json.dumps(c, sort_keys=True, indent=1, ensure_ascii=False), encoding="utf-8")


def _county_from_geographies(geos: dict) -> tuple[str | None, str | None]:
    for k, v in geos.items():
        if k.lower().startswith("counties") and v:
            return v[0].get("NAME"), v[0].get("GEOID")
    return None, None


def census_address(address: str, client) -> dict | None:
    r = net.get(GEOCODER, client, params={
        "address": address, "benchmark": "Public_AR_Current", "vintage": "Current_Current",
        "layers": "Counties", "format": "json",
    })
    r.raise_for_status()
    matches = r.json().get("result", {}).get("addressMatches", [])
    if not matches:
        return None
    m = matches[0]
    county, fips = _county_from_geographies(m.get("geographies", {}))
    comps = m.get("addressComponents", {})
    return {
        "lat": m["coordinates"]["y"], "lon": m["coordinates"]["x"], "matched": m.get("matchedAddress"),
        "state": comps.get("state"), "city": comps.get("city"), "county": county, "county_fips": fips,
    }


def census_coords(lat: float, lon: float, client) -> dict | None:
    r = net.get(COORDS, client, params={
        "x": lon, "y": lat, "benchmark": "Public_AR_Current", "vintage": "Current_Current",
        "layers": "Counties", "format": "json",
    })
    r.raise_for_status()
    county, fips = _county_from_geographies(r.json().get("result", {}).get("geographies", {}))
    return {"county": county, "county_fips": fips} if fips else None


@lru_cache
def gazetteer() -> dict[tuple[str, str], tuple[float, float, str]]:
    if not GAZ_ZIP.exists():
        with net.client() as c:
            net.download(GAZ_URL, GAZ_ZIP, c)
    with zipfile.ZipFile(GAZ_ZIP) as z:
        name = next(n for n in z.namelist() if n.endswith(".txt"))
        text = z.read(name).decode("utf-8", errors="replace")
    out = {}
    delim = "|" if text.split("\n", 1)[0].count("|") > 2 else "\t"   # 2025 files are pipe-delimited
    for row in csv.DictReader(io.StringIO(text), delimiter=delim):
        row = {k.strip(): v.strip() for k, v in row.items() if k}
        full = row["NAME"]
        base = re.sub(r"\s+(city|town|village|borough|CDP|municipality|city and borough|township)$", "", full, flags=re.I)
        key = (row["USPS"], base.lower())
        # Prefer incorporated places over CDPs when names collide.
        if key not in out or full.endswith(" CDP") is False:
            out[key] = (float(row["INTPTLAT"]), float(row["INTPTLONG"]), full)
    return out


COUSUB_URL = "https://www2.census.gov/geo/docs/maps-data/data/gazetteer/2025_Gazetteer/2025_Gaz_cousubs_national.zip"
COUSUB_ZIP = RAW / "census" / "2025_Gaz_cousubs_national.zip"
SOURCE_GAZETTEER_COUSUB = "src-census-gazetteer-2025-cousubs"
_SUFFIXES = r"\s+(charter township|township|city|town|village|borough|CDP|municipality|plantation|gore|grant)$"


@lru_cache
def gazetteer_cousubs() -> dict[tuple[str, str], tuple[float, float, str]]:
    """County subdivisions (townships, New England towns): internal points."""
    if not COUSUB_ZIP.exists():
        with net.client() as c:
            net.download(COUSUB_URL, COUSUB_ZIP, c)
    with zipfile.ZipFile(COUSUB_ZIP) as z:
        name = next(n for n in z.namelist() if n.endswith(".txt"))
        text = z.read(name).decode("utf-8", errors="replace")
    delim = "|" if text.split("\n", 1)[0].count("|") > 2 else "\t"
    out = {}
    for row in csv.DictReader(io.StringIO(text), delimiter=delim):
        row = {k.strip(): v.strip() for k, v in row.items() if k}
        base = re.sub(_SUFFIXES, "", row["NAME"], flags=re.I).lower()
        out.setdefault((row["USPS"], base), (float(row["INTPTLAT"]), float(row["INTPTLONG"]), row["NAME"]))
    return out


@lru_cache
def gazetteer_candidates() -> dict[tuple[str, str], list[tuple[float, float, str, str]]]:
    """Every place and county subdivision by (state, base name): [(lat, lon, full name, source id)].
    Names repeat within a state (Ohio has many Orange and Union townships), so all are kept."""
    out: dict[tuple[str, str], list] = {}
    for zpath, sid in ((GAZ_ZIP, SOURCE_GAZETTEER), (COUSUB_ZIP, SOURCE_GAZETTEER_COUSUB)):
        if not zpath.exists():
            (gazetteer if sid == SOURCE_GAZETTEER else gazetteer_cousubs)()
        with zipfile.ZipFile(zpath) as z:
            text = z.read(next(n for n in z.namelist() if n.endswith(".txt"))).decode("utf-8", errors="replace")
        delim = "|" if text.split("\n", 1)[0].count("|") > 2 else "\t"
        for row in csv.DictReader(io.StringIO(text), delimiter=delim):
            row = {k.strip(): v.strip() for k, v in row.items() if k}
            base = re.sub(_SUFFIXES, "", row["NAME"], flags=re.I).lower()
            out.setdefault((row["USPS"], base), []).append(
                (float(row["INTPTLAT"]), float(row["INTPTLONG"]), row["NAME"], sid))
    return out


def _norm_county(c: str | None) -> str:
    return re.sub(r"\s+(county|parish|borough|census area|city and borough|municipality)$", "", (c or "").strip(),
                  flags=re.I).lower()


def place_point(name: str, state: str, county: str | None = None) -> tuple[float, float, str, str] | None:
    """Internal point of a named municipality (place or county subdivision). -> (lat, lon, full name, source id)

    The name's own type word narrows the match ("Orange Township" matches townships only). A stated county
    narrows it further. If more than one distinct place is still possible, the result is None: the caller
    falls back to the county or holds the record back, rather than guessing."""
    from tracker import geo
    raw = re.sub(r"\s+twp\.?$", " Township", name.strip(), flags=re.I)        # "Newport Twp." -> "Newport Township"
    raw = re.sub(r"\s+boro\.?$", " Borough", raw, flags=re.I)
    base = re.sub(r"^(city|town|village|borough|township) of\s+", "", re.sub(_SUFFIXES, "", raw, flags=re.I).lower())
    kind = re.search(_SUFFIXES, raw, flags=re.I) or re.match(r"^(city|town|village|borough|township) of\s+", raw, re.I)
    want = (kind.group(1).lower() if kind else None)
    # "Colorado City" is a city named Colorado City: try the full name before the name without its type word.
    full = re.sub(r"^(city|town|village|borough|township) of\s+", "", raw.lower())
    cands = list(gazetteer_candidates().get((state, full), [])) if full != base else []
    if cands:
        want = None
    else:
        cands = list(gazetteer_candidates().get((state, base), []))
    if want:
        typed = [c for c in cands if c[2].lower().endswith(" " + want) or (want == "township" and "township" in c[2].lower())]
        cands = typed or cands
    if county:
        cn = _norm_county(county)
        in_cty = []
        for c in cands:
            cty = geo.county_for(c[0], c[1])
            if cty and (cty.get("NAME") or "").lower() == cn:
                in_cty.append(c)
        # A town that straddles a county line has its internal point in one county only; if none falls in
        # the stated county, keep the name-only candidates (still subject to the ambiguity check below).
        cands = in_cty or cands
    if not want and len(cands) > 1:
        # A bare name ("Union") refers to the incorporated city or village when exactly one exists.
        inc = [c for c in cands if c[3] == SOURCE_GAZETTEER and not c[2].endswith(" CDP")]
        if len(inc) == 1:
            cands = inc
    if not cands:
        return None
    # Prefer an incorporated place over a CDP; distinct candidates more than 10 km apart are ambiguous.
    cands.sort(key=lambda c: (c[2].endswith(" CDP"), c[3] != SOURCE_GAZETTEER))
    first = cands[0]
    far = [c for c in cands[1:] if abs(c[0] - first[0]) > 0.09 or abs(c[1] - first[1]) > 0.12]
    if far:
        return None
    return first


def parse_city_state(address: str) -> tuple[str | None, str | None]:
    """'..., Fayetteville, GA 30214' -> ('Fayetteville', 'GA'). Only what the address states."""
    parts = [p.strip() for p in address.split(",") if p.strip()]
    for i in range(len(parts) - 1, 0, -1):
        m = re.match(r"^([A-Za-z .]+?)\s*(\d{5}(-\d{4})?)?$", parts[i])
        if not m:
            continue
        token = m.group(1).strip()
        st = token.upper() if token.upper() in USPS else STATE_NAMES.get(token.lower())
        if st:
            city = parts[i - 1]
            if re.search(r"\d", city):     # previous part is a street, not a city
                return None, st
            return city, st
    return None, None


_HOUSE_NUMBER = re.compile(r"^\s*\d+[A-Za-z]?(\s*[-\u2013\u2014]\s*\d+[A-Za-z]?)?\s+\S")


def has_house_number(address: str) -> bool:
    """True when the address starts with a street number or number range ("13360 Miller Rd", "3525-3543 Portugee Rd")."""
    return bool(_HOUSE_NUMBER.match(address or ""))


def geocode(address: str, client) -> GeoResult | None:
    cache = _load_cache()
    # Only an address with a house number is placed at street precision. A road name alone
    # ("Co Rd 42", "off Ampad Rd.", an intersection) gives a point somewhere on that road: it is kept
    # but marked approximate (hollow dot, labeled "on the named road").
    has_number = has_house_number(address)
    key = ("addr:" if has_number else "addr-no-number:") + address.strip()
    if key in cache:
        hit = cache[key]
        return GeoResult(**hit) if hit else None
    res = None
    try:
        m = census_address(address, client)
    except Exception:
        m = None
    if m:
        # Without a house number the match is a point on the named road: kept, but marked approximate.
        res = GeoResult(
            lat=m["lat"], lon=m["lon"], precision="street", approximate=not has_number, state=m["state"],
            county=m["county"], county_fips=m["county_fips"], municipality=(m["city"] or "").title() or None,
            matched=m["matched"], source_id=SOURCE_GEOCODER,
        )
    else:
        city, st = parse_city_state(address)
        if city and st:
            hit = gazetteer().get((st, city.lower()))
            if hit:
                lat, lon, full = hit
                cty = None
                try:
                    cty = census_coords(lat, lon, client)
                except Exception:
                    pass
                res = GeoResult(
                    lat=lat, lon=lon, precision="municipality", approximate=True, state=st,
                    county=(cty or {}).get("county"), county_fips=(cty or {}).get("county_fips"),
                    municipality=city, matched=full, source_id=SOURCE_GAZETTEER,
                )
    cache[key] = res.__dict__ if res else None
    _save_cache(cache)
    return res
