"""Point-in-polygon lookups against Census cartographic boundaries (1:500k, public domain).

Used to assign counties to points from datasets that don't state one, and by the QA test that every
project's coordinates fall inside its stated state.
"""

from __future__ import annotations

import zipfile
from functools import lru_cache
from pathlib import Path

import shapefile  # pyshp
from shapely.geometry import Point, shape
from shapely.strtree import STRtree

from tracker import net
from tracker.config import RAW

BASE = "https://www2.census.gov/geo/tiger/GENZ2025/shp"
DIR = RAW / "census" / "500k"
SOURCE_COUNTIES = "src-census-cb-2025-county-500k"
SOURCE_URL = "https://www.census.gov/geographies/mapping-files/time-series/geo/cartographic-boundary.html"


def _ensure(name: str) -> Path:
    shp = DIR / f"{name}.shp"
    if not shp.exists():
        z = DIR / f"{name}.zip"
        with net.client(timeout=300) as c:
            net.download(f"{BASE}/{name}.zip", z, c)
        with zipfile.ZipFile(z) as zf:
            zf.extractall(DIR)
    return shp


class _Index:
    def __init__(self, shp: Path, fields: tuple[str, ...]):
        r = shapefile.Reader(str(shp))
        names = [f[0] for f in r.fields[1:]]
        self.geoms, self.attrs = [], []
        for sr in r.iterShapeRecords():
            rec = dict(zip(names, sr.record))
            self.geoms.append(shape(sr.shape.__geo_interface__))
            self.attrs.append({k: rec.get(k) for k in fields})
        self.tree = STRtree(self.geoms)

    def lookup(self, lat: float, lon: float) -> dict | None:
        p = Point(lon, lat)
        for i in self.tree.query(p):
            if self.geoms[i].covers(p):
                return self.attrs[i]
        return None

    def nearest_distance_deg(self, lat: float, lon: float, attr: str, value: str) -> float | None:
        p = Point(lon, lat)
        ds = [g.distance(p) for g, a in zip(self.geoms, self.attrs) if a.get(attr) == value]
        return min(ds) if ds else None


@lru_cache
def counties() -> _Index:
    return _Index(_ensure("cb_2025_us_county_500k"), ("GEOID", "NAME", "NAMELSAD", "STUSPS", "STATEFP"))


@lru_cache
def states() -> _Index:
    return _Index(_ensure("cb_2025_us_state_500k"), ("GEOID", "NAME", "STUSPS"))


def county_for(lat: float, lon: float) -> dict | None:
    """{'GEOID': '48441', 'NAMELSAD': 'Taylor County', 'STUSPS': 'TX', ...} or None."""
    return counties().lookup(lat, lon)


def state_for(lat: float, lon: float) -> str | None:
    hit = states().lookup(lat, lon)
    return hit["STUSPS"] if hit else None


def county_point(name: str, usps: str) -> tuple[float, float, str, str] | None:
    """A point inside the named county (representative point). -> (lat, lon, NAMELSAD, GEOID)"""
    idx = counties()
    want = name.lower().replace(" county", "").replace(" parish", "").strip()
    for g, a in zip(idx.geoms, idx.attrs):
        if a["STUSPS"] == usps and (a["NAME"] or "").lower() == want:
            p = g.representative_point()
            return p.y, p.x, a["NAMELSAD"], a["GEOID"]
    return None


def in_state(lat: float, lon: float, usps: str, tolerance_m: float = 500.0) -> bool:
    """True if the point is inside the state, or within tolerance of its boundary (coastal points)."""
    if state_for(lat, lon) == usps:
        return True
    d = states().nearest_distance_deg(lat, lon, "STUSPS", usps)
    return d is not None and d * 111_000 <= tolerance_m
