"""PNNL IM3 Open Source Data Center Atlas (ODbL), current version v2026.11.02.

The package is downloaded by hand (the documented command-line download needs a login) and committed
under data/sources/pnnl/. The daily job only checks the public records API for a newer version.
Atlas ids are OSM ids with the type prefix removed; the layer tells point (node) from polygon.
Every Atlas facility is "existing" per the dataset's own description, so status = operating.
"""

from __future__ import annotations

import csv
from datetime import date, datetime, timezone

from tracker.config import DATA
from tracker.ingest.common import Feature
from tracker.models import Source

DIR = DATA / "sources" / "pnnl"
VERSION = "v2026.11.02"
DOI_URL = "https://doi.org/10.57931/17054299"
RECORD_URL = "https://data.msdlive.org/records/qxpk8-yae09"     # the DOI resolves here
RECORD_API = "https://data.msdlive.org/api/records/qxpk8-yae09/versions?allversions=true&sort=version"

SOURCE = Source(
    id=f"src-pnnl-im3-atlas-{VERSION}",
    url=RECORD_URL,
    publisher="Pacific Northwest National Laboratory (IM3), data derived from OpenStreetMap",
    title=f"IM3 Open Source Data Center Atlas {VERSION} (Mongird, Vernon, Burleyson, Akdemir & Rice, 2026), doi:10.57931/17054299",
    pub_date=date(2026, 11, 2),
    retrieved_at=datetime(2026, 12, 14, tzinfo=timezone.utc),
    tier=2, license="ODbL-1.0", kind="dataset",
)


def _county_fips(row: dict) -> str | None:
    cid = (row.get("county_id") or "").strip()
    sid = (row.get("state_id") or "").strip()
    if not cid:
        return None
    if cid.isdigit() and len(cid) == 5:
        return cid
    if cid.isdigit() and sid.isdigit():
        return sid.zfill(2) + cid.zfill(3)
    return None


def csv_path():
    hits = sorted(DIR.glob("*.csv"))
    return hits[0] if hits else None


def load() -> tuple[list[Feature], list[Source]]:
    path = csv_path()
    if path is None:
        return [], []
    feats = []
    seen = set()
    s = SOURCE.id
    with open(path, encoding="utf-8-sig") as f:
        for row in csv.DictReader(f):
            layer = (row.get("type") or "").strip() or "point"
            raw_id = row["id"].strip()
            num = str(int(raw_id)) if raw_id.isdigit() else raw_id      # ids are zero-padded to 11 digits
            key = f"pnnl:{layer}/{num}"
            # Rows that straddle a county line repeat with different county info; keep the first.
            if key in seen:
                continue
            seen.add(key)
            try:
                lat, lon = float(row["lat"]), float(row["lon"])
            except (TypeError, ValueError):
                continue
            usps = (row.get("state_abb") or "").strip().upper() or None
            sqft = row.get("sqft")
            area_m2 = float(sqft) * 0.09290304 if sqft not in (None, "", "nan") else None
            feat = Feature(key=key, dataset="pnnl", kind=layer, lat=lat, lon=lon, state=usps, area_m2=area_m2)
            feat.locators[s] = RECORD_URL
            feat.set("name", (row.get("name") or "").strip() or None, s)
            feat.set("operator", (row.get("operator") or "").strip() or None, s)
            feat.set("lat", lat, s)
            feat.set("lon", lon, s)
            feat.set("location_precision", "street" if layer == "point" else "exact", s)
            feat.set("state", usps, s)
            county = (row.get("county") or "").strip()
            if county:
                feat.set("county", county, s)
            feat.set("county_fips", _county_fips(row), s)
            feat.set("status", "operating", s)
            feat.set("status_detail", "existing facility per PNNL IM3 Atlas", s)
            feat.set("status_as_of", SOURCE.pub_date, s)
            feats.append(feat)
    return feats, [SOURCE]
