"""Turn the filtered Geofabrik extracts (data/sources/osm/*.jsonl) into Features."""

from __future__ import annotations

import json
from datetime import date, datetime, timezone

from tracker.config import DATA
from tracker.geocode import STATE_NAMES
from tracker.ingest.common import Feature
from tracker.models import Source

DIR = DATA / "sources" / "osm"


def _usps(slug: str) -> str | None:
    return STATE_NAMES.get(slug.replace("-", " "))


def status_of(matched: list[str], tags: dict) -> str:
    """What the map says. `matched` holds the data center tags. The land or building can be marked as under
    construction separately (`landuse=construction`, `building=construction`), and a name can say "Proposed"."""
    if any(m.startswith("proposed:") for m in matched) or tags.get("name", "").lower().startswith("proposed "):
        return "planned"
    if any(m.startswith("construction") for m in matched) or "construction" in (tags.get("landuse"), tags.get("building")):
        return "under_construction"
    return "operating"


def source_for(slug: str, meta: dict) -> Source:
    """One source per state extract, dated by that extract: states are refreshed on different days."""
    stamp, ret = meta.get("extract_timestamp"), datetime.fromisoformat(meta["retrieved_at"])
    pub = date.fromisoformat(stamp[:10]) if stamp else None
    return Source(
        id=f"src-osm-{slug}-{(pub or ret.date()).isoformat()}",
        url=f"https://download.geofabrik.de/north-america/us/{slug}.html",
        publisher="OpenStreetMap contributors (extract by Geofabrik)",
        title=f"OpenStreetMap extract, {slug.replace('-', ' ').title()}: data-center features",
        pub_date=pub, retrieved_at=ret, tier=2, license="ODbL-1.0", kind="dataset",
    )


def loaded_states() -> set[str]:
    """USPS codes of the state extracts present (the ones load() reads)."""
    mpath = DIR / "_manifest.json"
    if not mpath.exists():
        return set()
    manifest = json.loads(mpath.read_text(encoding="utf-8"))
    return {_usps(slug) for slug, meta in manifest.items() if "error" not in meta and (DIR / f"{slug}.jsonl").exists()}


def load() -> tuple[list[Feature], list[Source]]:
    mpath = DIR / "_manifest.json"
    if not mpath.exists():
        return [], []
    manifest = json.loads(mpath.read_text(encoding="utf-8"))
    feats, srcs = [], []
    for slug, meta in sorted(manifest.items()):
        path = DIR / f"{slug}.jsonl"
        if "error" in meta or not path.exists():
            continue
        usps = _usps(slug)
        src = source_for(slug, meta)
        srcs.append(src)
        with open(path, encoding="utf-8") as f:
            for line in f:
                r = json.loads(line)
                tags = r["tags"]
                if r["osm_type"] == "node":
                    kind = "point"
                elif "building" in tags and tags.get("building") not in ("no",):
                    kind = "building"
                else:
                    kind = "campus"
                key = f"osm:{r['osm_type']}/{r['osm_id']}"
                feat = Feature(key=key, dataset="osm", kind=kind, lat=r["lat"], lon=r["lon"], state=usps,
                               area_m2=r.get("area_m2"))
                s = src.id
                feat.locators[s] = f"https://www.openstreetmap.org/{r['osm_type']}/{r['osm_id']}"
                feat.set("name", tags.get("name"), s)
                if tags.get("alt_name"):
                    feat.set("alias", tags["alt_name"], s)
                feat.set("operator", tags.get("operator"), s)
                feat.set("owner", tags.get("owner"), s)
                addr = " ".join(x for x in [tags.get("addr:housenumber"), tags.get("addr:street")] if x)
                if addr and tags.get("addr:city"):
                    addr = f"{addr}, {tags['addr:city']}"
                feat.set("address", addr or None, s)
                feat.set("municipality", tags.get("addr:city"), s)
                feat.set("lat", r["lat"], s)
                feat.set("lon", r["lon"], s)
                feat.set("location_precision", "exact" if r["osm_type"] != "node" else "street", s)
                feat.set("state", usps, s)
                feat.set("status", status_of(r["matched"], tags), s)
                if src.pub_date:
                    feat.set("status_as_of", src.pub_date, s)
                feats.append(feat)
    return feats, srcs
