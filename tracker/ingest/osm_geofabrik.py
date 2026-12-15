"""OpenStreetMap data-center features from Geofabrik per-state extracts (ODbL).

For each state: download <state>-latest.osm.pbf, keep only features carrying a data-center tag,
write them to data/raw/osm/<state>.jsonl, record the extract's timestamp, delete the PBF.
The main Overpass instance is not used: its usage policy excludes commercial apps (docs/SOURCES.md).

Run:  python -m tracker.ingest.osm_geofabrik [--states delaware texas ...]
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

import osmium
from pyproj import Geod
from shapely.geometry import MultiPolygon, Polygon

from tracker import net
from tracker.config import RAW

BASE = "https://download.geofabrik.de/north-america/us"

STATES = [
    "alabama", "alaska", "arizona", "arkansas", "california", "colorado", "connecticut", "delaware",
    "district-of-columbia", "florida", "georgia", "hawaii", "idaho", "illinois", "indiana", "iowa",
    "kansas", "kentucky", "louisiana", "maine", "maryland", "massachusetts", "michigan", "minnesota",
    "mississippi", "missouri", "montana", "nebraska", "nevada", "new-hampshire", "new-jersey",
    "new-mexico", "new-york", "north-carolina", "north-dakota", "ohio", "oklahoma", "oregon",
    "pennsylvania", "rhode-island", "south-carolina", "south-dakota", "tennessee", "texas", "utah",
    "vermont", "virginia", "washington", "west-virginia", "wisconsin", "wyoming",
]

# (key, value) pairs that mark a data center. The first five are the brief's list; the last two are
# common variants of the same tagging.
TARGET_TAGS = [
    ("telecom", "data_center"),
    ("building", "data_center"),
    ("industrial", "data_centre"),
    ("construction:telecom", "data_center"),
    ("proposed:telecom", "data_center"),
    ("industrial", "data_center"),
    ("construction", "data_center"),
]
# Tags copied into the output. Anything else is dropped.
KEEP_KEYS = {
    "name", "alt_name", "old_name", "operator", "owner", "brand", "ref", "website",
    "addr:housenumber", "addr:street", "addr:city", "addr:postcode", "addr:state",
    "start_date", "opening_date", "construction", "building", "telecom", "industrial",
    "construction:telecom", "proposed:telecom", "disused:telecom", "abandoned:telecom", "landuse",
}

# Filtered features are small and committed (ODbL, attributed); the PBFs are transient.
OUT_DIR = RAW.parent / "sources" / "osm"
PBF_DIR = RAW / "osm"
GEOD = Geod(ellps="WGS84")

# Brief section 9, Phase 2 priority order; states not listed follow alphabetically.
PRIORITY = [
    "texas", "virginia", "georgia", "ohio", "arizona", "pennsylvania",
    "illinois", "indiana", "north-carolina", "south-carolina", "louisiana", "oklahoma", "wisconsin",
    "michigan", "new-mexico", "new-york", "oregon", "iowa", "nevada", "minnesota", "missouri",
    "kentucky", "tennessee", "utah", "wyoming", "nebraska", "colorado", "maryland", "washington",
]
ORDERED_STATES = PRIORITY + [s for s in STATES if s not in PRIORITY]


def matched_tags(tags) -> list[str]:
    return [f"{k}={v}" for k, v in TARGET_TAGS if tags.get(k) == v]


def _ring(ring) -> list[tuple[float, float]]:
    return [(n.lon, n.lat) for n in ring]


def area_geometry(area) -> MultiPolygon | None:
    polys = []
    for outer in area.outer_rings():
        try:
            shell = _ring(outer)
            holes = [_ring(inner) for inner in area.inner_rings(outer)]
        except osmium.InvalidLocationError:
            return None
        if len(shell) >= 4:
            polys.append(Polygon(shell, holes))
    return MultiPolygon(polys) if polys else None


def extract(pbf: Path) -> list[dict]:
    flt = osmium.filter.TagFilter(*TARGET_TAGS)
    fp = osmium.FileProcessor(pbf).with_locations().with_areas(flt).with_filter(flt)
    out = []
    for obj in fp:
        tags = obj.tags
        hits = matched_tags(tags)
        if not hits:
            continue
        rec = {"tags": {k: tags[k] for k in KEEP_KEYS if k in tags}, "matched": hits}
        if obj.is_node():
            if not obj.location.valid():
                continue
            rec.update(osm_type="node", osm_id=obj.id, lat=obj.location.lat, lon=obj.location.lon, area_m2=None)
        elif obj.is_area():
            geom = area_geometry(obj)
            if geom is None or geom.is_empty:
                continue
            c = geom.representative_point() if not geom.is_valid else geom.centroid
            area_m2 = abs(GEOD.geometry_area_perimeter(geom)[0])
            rec.update(
                osm_type="way" if obj.from_way() else "relation",
                osm_id=obj.orig_id(),
                lat=round(c.y, 7),
                lon=round(c.x, 7),
                area_m2=round(area_m2, 1),
            )
        else:
            continue  # plain ways and relations: their areas arrive as area objects
        out.append(rec)
    return out


def header_timestamp(pbf: Path) -> str | None:
    h = osmium.io.Reader(str(pbf), osmium.osm.osm_entity_bits.NOTHING).header()
    return h.get("osmosis_replication_timestamp") or None


def _read_manifest() -> dict:
    path = OUT_DIR / "_manifest.json"
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}


def _write_manifest(manifest: dict) -> None:
    (OUT_DIR / "_manifest.json").write_text(json.dumps(manifest, indent=2, sort_keys=True), encoding="utf-8", newline="\n")


def due(manifest: dict, now: datetime, limit: int, min_age_days: float = 6) -> list[str]:
    """States to refresh today: those never loaded first, then the longest unrefreshed. Spreading the
    states over the week refreshes each one weekly without a large download on one day."""
    def age(st: str) -> float:
        seen = manifest.get(st, {}).get("checked_at") or manifest.get(st, {}).get("retrieved_at")
        return (now - datetime.fromisoformat(seen)).total_seconds() / 86400 if seen else float("inf")
    ready = [st for st in ORDERED_STATES if age(st) >= min_age_days]
    ready.sort(key=lambda st: -age(st))          # stable: ties keep the priority order
    return ready[:limit]


def process(st: str, c, manifest: dict, keep_pbf: bool = False, force: bool = False) -> str:
    """Refresh one state. Raises on failure; the state's last good file and manifest entry are kept."""
    url = f"{BASE}/{st}-latest.osm.pbf"
    pbf = PBF_DIR / f"{st}-latest.osm.pbf"
    prev = manifest.get(st, {})
    t0 = time.time()
    try:
        head = c.head(url)
        head.raise_for_status()
        last_mod = head.headers.get("last-modified")
        stamp = datetime.now(timezone.utc).isoformat(timespec="seconds")
        if not force and last_mod and prev.get("last_modified") == last_mod and "error" not in prev:
            manifest[st] = {**prev, "checked_at": stamp}
            return f"unchanged since {last_mod}"
        net.download(url, pbf, c)
        size = pbf.stat().st_size
        feats = extract(pbf)
        before = prev.get("features", 0)
        if before >= 5 and len(feats) < before / 2 and not force:
            raise ValueError(f"{len(feats)} features, down from {before}; not applied, check by hand (--force applies it)")
        ts = header_timestamp(pbf)
        for f in feats:
            f["state_slug"] = st
        with open(OUT_DIR / f"{st}.jsonl", "w", encoding="utf-8", newline="\n") as fh:
            for f in sorted(feats, key=lambda r: (r["osm_type"], r["osm_id"])):
                fh.write(json.dumps(f, sort_keys=True) + "\n")
        manifest[st] = {"url": url, "last_modified": last_mod, "extract_timestamp": ts, "retrieved_at": stamp,
                        "checked_at": stamp, "pbf_bytes": size, "features": len(feats)}
        return f"{len(feats)} features, {size / 1e6:.0f} MB, {time.time() - t0:.0f}s"
    finally:
        if pbf.exists() and not keep_pbf:
            pbf.unlink()


def run(states: list[str], keep_pbf: bool = False, force: bool = False, budget_s: float | None = None) -> dict[str, str]:
    """-> {state: result}. One failing state never blocks the others. After budget_s seconds no further
    state is started; the rest stay due and are picked up by the next run."""
    start = time.monotonic()
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    PBF_DIR.mkdir(parents=True, exist_ok=True)
    manifest = _read_manifest()
    out = {}
    with net.client(timeout=600) as c:
        for st in states:
            if budget_s is not None and time.monotonic() - start > budget_s:
                break
            try:
                out[st] = process(st, c, manifest, keep_pbf, force)
            except Exception as e:  # noqa: BLE001
                out[st] = f"FAILED {e!r}"
                if "features" not in manifest.get(st, {}):      # never loaded: record why
                    manifest[st] = {"url": f"{BASE}/{st}-latest.osm.pbf", "error": repr(e)}
            print(f"{st}: {out[st]}", file=sys.stderr if out[st].startswith("FAILED") else sys.stdout, flush=True)
            _write_manifest(manifest)
    return out


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--states", nargs="*", default=ORDERED_STATES)
    ap.add_argument("--keep-pbf", action="store_true")
    ap.add_argument("--force", action="store_true", help="re-download even if unchanged")
    a = ap.parse_args(argv)
    bad = [s for s in a.states if s not in STATES]
    if bad:
        ap.error(f"unknown states: {bad}")
    run(a.states, a.keep_pbf, a.force)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
