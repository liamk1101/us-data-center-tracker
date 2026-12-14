"""Epoch AI, AI data centers dataset (CC BY 4.0). Large AI campuses.

- Status comes from Epoch's dated construction timeline (satellite imagery and permits):
  operating if Epoch records buildings operational by today, under construction if Epoch records
  site work by today, planned if every timeline entry is in the future.
- Epoch's capital cost is calculated from IT power, so it is stored ONLY as cost_estimate_usd,
  labeled "Epoch AI", and never counted as disclosed.
- Owner and users are taken only when Epoch tags them #confident.
- Locations: Census geocoder on Epoch's stated address; sites with no address are held back.
"""

from __future__ import annotations

import csv
import re
from collections import defaultdict
from datetime import date, datetime, timezone
from pathlib import Path

from tracker import geocode, net
from tracker.config import DATA, RAW
from tracker.ingest.common import Feature
from tracker.models import Source

SRC_DIR = DATA / "sources" / "epoch"
MAIN_URL = "https://epoch.ai/data/data_centers/data_centers.csv"
TIMELINES_URL = "https://epoch.ai/data/data_centers/data_center_timelines.csv"
PAGE_URL = "https://epoch.ai/data/ai-data-centers"
LICENSE = "CC-BY-4.0"
STARTED = re.compile(r"\b(land clearing begins|construction begins|foundation work begins)\b", re.I)


def fetch() -> None:
    """Refresh the committed snapshot from epoch.ai (no key)."""
    SRC_DIR.mkdir(parents=True, exist_ok=True)
    with net.client() as c:
        for url in (MAIN_URL, TIMELINES_URL):
            r = net.get(url, c)
            r.raise_for_status()
            (SRC_DIR / url.rsplit("/", 1)[1]).write_bytes(r.content)


def confident(value: str) -> list[str]:
    """'Oracle #confident, Foo #likely' -> ['Oracle']"""
    out = []
    for part in value.split(","):
        part = part.strip()
        if "#confident" in part:
            out.append(part.replace("#confident", "").strip())
    return [p for p in out if p]


def sources(snapshot_date: date, retrieved: datetime) -> tuple[Source, Source]:
    main = Source(
        id=f"src-epoch-ai-data-centers-{snapshot_date.isoformat()}",
        url=PAGE_URL, publisher="Epoch AI", title="AI data centers (data_centers.csv)",
        pub_date=snapshot_date, retrieved_at=retrieved, tier=2, license=LICENSE, kind="dataset",
    )
    tl = Source(
        id=f"src-epoch-ai-timelines-{snapshot_date.isoformat()}",
        url=TIMELINES_URL, publisher="Epoch AI", title="AI data centers: construction timelines (data_center_timelines.csv)",
        pub_date=snapshot_date, retrieved_at=retrieved, tier=2, license=LICENSE, kind="dataset",
    )
    return main, tl


def status_from_timeline(entries: list[dict], today: date) -> dict:
    past = [e for e in entries if date.fromisoformat(e["Date"]) <= today]
    future = [e for e in entries if date.fromisoformat(e["Date"]) > today]
    out: dict = {}
    if past:
        last = past[-1]
        blds = float(last["Buildings operational"] or 0)
        mw = float(last["Power (MW)"] or 0)
        if blds > 0 or mw > 0:
            out["status"] = "operating"
            n = int(blds)
            more = future and float(future[-1]["Power (MW)"] or 0) > mw
            detail = f"{n} building{'s' if n != 1 else ''} operational per Epoch AI timeline"
            out["status_detail"] = detail + ("; further buildings expected" if more else "")
        else:
            out["status"] = "under_construction"
            out["status_detail"] = "site work or construction recorded in Epoch AI timeline"
            out["stage"] = "site_work"
        out["status_as_of"] = date.fromisoformat(last["Date"])
        first = past[0]
        if STARTED.search(first["Construction status"]):
            out["construction_start_date"] = date.fromisoformat(first["Date"])
    elif future:
        out["status"] = "planned"
        out["status_as_of"] = today
    return out


def load(today: date | None = None, client=None) -> tuple[list[Feature], list[Source], list[dict]]:
    """Returns (features, sources, held_back)."""
    today = today or datetime.now(timezone.utc).date()
    main_csv, tl_csv = SRC_DIR / "data_centers.csv", SRC_DIR / "data_center_timelines.csv"
    if not main_csv.exists():
        fetch()
    snap = date.fromtimestamp(main_csv.stat().st_mtime)
    retrieved = datetime.fromtimestamp(main_csv.stat().st_mtime, tz=timezone.utc)
    s_main, s_tl = sources(snap, retrieved)
    geo_sources = {
        geocode.SOURCE_GEOCODER: Source(
            id=geocode.SOURCE_GEOCODER, url="https://geocoding.geo.census.gov/geocoder/",
            publisher="US Census Bureau", title="Census Geocoder (addresses to coordinates)",
            pub_date=None, retrieved_at=retrieved, tier=1, license="Public domain (US Government work)", kind="geocoder",
        ),
        geocode.SOURCE_GAZETTEER: Source(
            id=geocode.SOURCE_GAZETTEER,
            url="https://www.census.gov/geographies/reference-files/time-series/geo/gazetteer-files.html",
            publisher="US Census Bureau", title="2025 Gazetteer Files: Places (internal points)",
            pub_date=None, retrieved_at=retrieved, tier=1, license="Public domain (US Government work)", kind="geocoder",
        ),
    }

    timelines: dict[str, list[dict]] = defaultdict(list)
    with open(tl_csv, encoding="utf-8") as f:
        for r in csv.DictReader(f):
            timelines[r["Data center"]].append(r)
    for v in timelines.values():
        v.sort(key=lambda e: e["Date"])

    features, held = [], []
    own_client = client is None
    client = client or net.client()
    used_geo: set[str] = set()
    try:
        with open(main_csv, encoding="utf-8") as f:
            for r in csv.DictReader(f):
                if r["Country"] != "United States":
                    continue
                name = r["Name"].strip()
                addr = r["Address"].strip()
                if not addr:
                    held.append({"key": f"epoch:{name}", "reason": "no address in Epoch data; location not stated"})
                    continue
                g = geocode.geocode(addr, client)
                if g is None or g.state is None:
                    held.append({"key": f"epoch:{name}", "reason": f"address could not be geocoded: {addr}"})
                    continue
                used_geo.add(g.source_id)
                feat = Feature(key=f"epoch:{name}", dataset="epoch", kind="site", lat=g.lat, lon=g.lon, state=g.state)
                m = s_main.id
                feat.set("name", name, m)
                feat.set("address", addr, m)
                feat.set("lat", g.lat, m, g.source_id)
                feat.set("lon", g.lon, m, g.source_id)
                feat.set("location_precision", g.precision, g.source_id)
                feat.set("state", g.state, m, g.source_id)
                feat.set("municipality", g.municipality, g.source_id)
                feat.set("county", g.county, g.source_id)
                feat.set("county_fips", g.county_fips, g.source_id)
                if g.approximate:
                    feat.flags.append("location_approximate")
                owners = confident(r["Owner"])
                if owners:
                    feat.set("owner", ", ".join(owners), m)
                users = confident(r["Users"])
                if users:
                    feat.set("end_user", ", ".join(users), m)
                    feat.set("end_user_disclosed", True, m)
                mw = float(r["Current power (MW)"] or 0)
                if mw > 0:
                    feat.set("mw_facility", mw, m)
                    feat.set("mw_basis", "Epoch AI estimate of current facility power", m)
                cost = float(r["Current total capital cost (2025 USD billions)"] or 0)
                if cost > 0:
                    feat.set("cost_estimate_usd", round(cost * 1e9, -6), m)
                    feat.set("cost_estimate_by", "Epoch AI (2025 USD; calculated from IT power of the current build-out)", m)
                st = status_from_timeline(timelines.get(name, []), today)
                for k, v in st.items():
                    feat.set(k, v, s_tl.id)
                if "status" not in feat.facts:
                    held.append({"key": feat.key, "reason": "no Epoch timeline entries to set status"})
                    continue
                features.append(feat)
    finally:
        if own_client:
            client.close()
    srcs = [s_main, s_tl] + [geo_sources[g] for g in sorted(used_geo)]
    return features, srcs, held
