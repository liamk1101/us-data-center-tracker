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


def test_town_lookup_uses_county_and_refuses_ambiguity():
    from tracker.geocode import place_point
    hit = place_point("Orange Township", "OH", "Delaware County")
    assert hit and 40.0 < hit[0] < 40.4                          # not Orange village near Cleveland
    assert place_point("Orange Township", "OH") is None          # several Orange townships in Ohio
    assert place_point("Union", "OH")[2] == "Union city"         # the one incorporated Union


def test_possible_duplicates_lists_research_records_near_same_company():
    from tracker.models import Project
    from tracker.qa import company_key, possible_duplicates
    assert company_key("Amazon Data Services, Inc.") == company_key("Amazon Web Services") == "amazon"
    mk = lambda i, lat, lon, dev, keys, approx=False: Project(id=i, status="planned", state="OH", lat=lat, lon=lon, location_precision="street",
                                                              developer=dev, dataset_keys=keys, location_approximate=approx)
    ps = [mk("dc-new", 40.0, -83.0, "Amazon Data Services, Inc.", ["new:x"]),
          mk("dc-old", 40.01, -83.0, "Amazon Web Services", ["pnnl:1"]),            # 1.1 km, same company
          mk("dc-town", 40.0, -83.0, "Cologix", ["new:y"], approx=True),            # same point, other company
          mk("dc-town2", 40.0, -83.0, "Google", ["osm:z"], approx=True)]
    pairs = {(a, b) for a, _, b, *_ in possible_duplicates(ps)}
    assert ("dc-new", "dc-old") in pairs
    assert ("dc-town", "dc-town2") not in pairs


def test_map_features_marked_as_proposed_or_under_construction_are_not_operating():
    from tracker.ingest.osm_features import status_of
    built = ["telecom=data_center", "building=data_center"]
    assert status_of(built, {"name": "Proposed Data Center in Johnson Creek"}) == "planned"
    assert status_of(built, {"name": "Johnson Creek Data Center", "landuse": "industrial"}) == status_of(built, {}) == "operating"
    assert status_of(["construction=data_center"], {}) == "under_construction"
    # Meta's Richland Parish site: the data center tag says nothing about construction, the land use does
    assert status_of(["industrial=data_centre"], {"landuse": "construction", "industrial": "data_centre"}) == "under_construction"
    assert status_of(["telecom=data_center"], {"building": "construction"}) == "under_construction"


def test_an_address_matched_in_another_county_is_not_used(monkeypatch):
    from tracker import geocode, research
    hit = geocode.GeoResult(lat=37.74, lon=-81.12, precision="street", approximate=False, state="WV", county="Raleigh County",
                            county_fips="54081", municipality="Daniels", matched="30 MONARCH DR, DANIELS, WV", source_id="src-census-geocoder")
    monkeypatch.setattr(geocode, "geocode", lambda address, client: hit)
    srcs = {k: ["src-x"] for k in ("address", "county", "state")}
    vals = {"address": "30 Monarch Way", "state": "WV"}
    wrong = research._locate({**vals, "county": "Mason County"}, srcs, None, None)
    assert (wrong["precision"], wrong["approx"]) == ("county", True) and 38.5 < wrong["lat"] < 39.1
    assert research._locate({**vals, "county": "Raleigh County"}, srcs, None, None)["precision"] == "street"


def test_a_point_deep_inside_a_very_large_campus_joins_it():
    site = feat("osm:way/1", 35.2927, -101.5796, status="under_construction", kind="campus", dataset="osm")
    site.area_m2 = 24_000_000.0                                                                  # 2.8 km radius
    inside = feat("osm:node/2", 35.2878, -101.5968, status="under_construction", kind="point", dataset="osm")   # 1.7 km away
    outside = feat("osm:node/3", 35.2927, -101.5400, status="under_construction", kind="point", dataset="osm")  # 3.6 km away
    groups = sorted(sorted(f.key for f in g) for g in campus.cluster([site, inside, outside]))
    assert groups == [["osm:node/2", "osm:way/1"], ["osm:node/3"]]


def test_corrections_are_marked_and_ordinary_changes_stay_as_they_were():
    from tracker.models import ChangeLogEntry
    base = dict(date="2026-12-15T20:11:19Z", project_id="dc-x", field="status", old="operating", new="under_construction", applied_by="pipeline")
    assert "correction" not in ChangeLogEntry(**base).model_dump(mode="json")
    assert ChangeLogEntry(**base, correction=True).model_dump(mode="json")["correction"] is True
