"""Campus grouping: never merge existing records automatically, keep ids stable, cap campus size."""

from __future__ import annotations

from tracker.ingest.common import Feature
from tracker.resolve import campus

B = "src-test-boundary"


def feat(key, lat, lon, operator=None, status="operating", kind="building", dataset="pnnl"):
    f = Feature(key=key, dataset=dataset, kind=kind, lat=lat, lon=lon, state="VA")
    s = "src-test"
    f.set("name", key, s)
    f.set("operator", operator, s)
    f.set("lat", lat, s)
    f.set("lon", lon, s)
    f.set("location_precision", "exact", s)
    f.set("status", status, s)
    return f


def test_same_operator_nearby_groups_and_different_operators_do_not():
    a = feat("pnnl:building/1", 39.0, -77.5, "Equinix")
    b = feat("pnnl:building/2", 39.004, -77.5, "Equinix Inc.")       # ~450 m
    c = feat("pnnl:building/3", 39.0002, -77.5, "Digital Realty")     # ~22 m, other operator
    groups = campus.cluster([a, b, c])
    keysets = sorted(sorted(f.key for f in g) for g in groups)
    assert keysets == [["pnnl:building/1", "pnnl:building/2"], ["pnnl:building/3"]]


def test_chaining_is_capped():
    chain = [feat(f"pnnl:building/{i}", 39.0 + i * 0.008, -77.5, "Amazon Web Services") for i in range(6)]  # 890 m steps
    groups = campus.cluster(chain)
    for g in groups:
        assert campus._diag_m((min(f.lat for f in g), min(f.lon for f in g),
                               max(f.lat for f in g), max(f.lon for f in g))) <= campus.MAX_CAMPUS_DIAG
    assert len(groups) >= 2


def test_existing_records_are_never_merged():
    a = feat("pnnl:building/1", 39.0, -77.5, "Equinix")
    b = feat("pnnl:building/2", 39.004, -77.5, "Equinix")
    registry = {"pnnl:building/1": "dc-aaaaaaaaaa", "pnnl:building/2": "dc-bbbbbbbbbb"}
    (g,) = campus.cluster([a, b])
    parts = campus.split_by_record(g, registry)
    assert len(parts) == 2
    taken = set()
    projects = [campus.build_project(m, registry, B, taken, dup)[0] for m, dup in parts]
    assert {p.id for p in projects} == {"dc-aaaaaaaaaa", "dc-bbbbbbbbbb"}
    assert all(any(f.startswith("possible_duplicate:") for f in p.review_flags) for p in projects)


def test_ids_stable_and_split_flagged():
    a = feat("pnnl:building/1", 39.0, -77.5, "Equinix")
    b = feat("pnnl:building/2", 39.004, -77.5, "Equinix")
    registry: dict[str, str] = {}
    (g,) = campus.cluster([a, b])
    p1, _ = campus.build_project(g, registry, B, set())
    p2, _ = campus.build_project(g, dict(registry), B, set())
    assert p1.id == p2.id
    # Same record later splits in two: one part keeps the id, the other gets a new id and a flag.
    taken = set()
    q1, _ = campus.build_project([a], registry, B, taken)
    q2, notes = campus.build_project([b], registry, B, taken)
    assert q1.id == p1.id and q2.id != p1.id
    assert f"split_from:{p1.id}" in q2.review_flags and notes


def test_house_number_needed_for_street_precision():
    from tracker.geocode import has_house_number
    assert has_house_number("13360 Miller Rd NW")
    assert has_house_number("3525\u20133543 Portugee Rd, Sandston, VA 23150")
    assert has_house_number("14651-15249 Gold Coast Rd 68138 Papillion Nebraska")
    assert not has_house_number("Co Rd 42, Montgomery, AL 36105, USA")
    assert not has_house_number("off Ampad Rd. & Servistar Industrial Way, Westfield, MA")
    assert not has_house_number("PM7P+P3, St. Francisville, LA 70775")


def test_newer_source_status_shown_and_conflict_kept():
    atlas = feat("pnnl:building/9", 39.0, -77.5, "PowerHouse")
    atlas.set("status_as_of", "2026-11-02", "src-atlas")
    atlas.facts["status"].sources[:] = ["src-atlas"]
    osm = feat("osm:way/9", 39.0, -77.5, "PowerHouse", status="under_construction", dataset="osm")
    osm.set("status_as_of", "2026-12-13", "src-osm")
    osm.facts["status"].sources[:] = ["src-osm"]
    osm.area_m2 = 1.0                      # smaller footprint: the Atlas row is the location anchor
    atlas.area_m2 = 2.0
    (g,) = campus.cluster([atlas, osm])
    p, _ = campus.build_project(g, {}, B, set())
    assert p.status == "under_construction"
    (c,) = [c for c in p.conflicts if c.field == "status"]
    assert [v.value for v in c.values] == ["under_construction", "operating"]
    assert c.displayed_source_id == "src-osm" and "most recent" in c.note
