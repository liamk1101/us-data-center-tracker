"""QA on the published site data (data/published). Runs after `python -m tracker build`."""

from __future__ import annotations

import json
import math
import re
from datetime import date, datetime

import pytest
import yaml

from tracker import geo
from tracker.config import MASTER, PUBLISHED, allowlist
from tracker.models import Project, Source, fact_fields
from tracker.publish.site import PIPELINE, STATE_NAME, mw_of
from tracker.store import read_jsonl, SOURCES
from tracker.verify.gate import classify

pytestmark = pytest.mark.skipif(not (PUBLISHED / "projects.json").exists(), reason="no build yet")


def load(name):
    return json.loads((PUBLISHED / name).read_text(encoding="utf-8"))


@pytest.fixture(scope="module")
def projects() -> list[Project]:
    return [Project.model_validate(p) for p in load("projects.json")["projects"]]


@pytest.fixture(scope="module")
def sources() -> dict:
    return load("sources.json")["sources"]


@pytest.fixture(scope="module")
def manifest() -> dict:
    return load("manifest.json")


def test_schema(projects, sources):
    assert projects
    for s in sources.values():
        Source.model_validate(s)
    assert len({p.id for p in projects}) == len(projects)


def test_every_fact_has_a_source(projects, sources):
    for p in projects:
        for field in fact_fields(p):
            ids = p.field_sources.get(field)
            assert ids, f"{p.id}.{field} has no source"
            for sid in ids:
                assert sid in sources, f"{p.id}.{field} cites unknown source {sid}"
        for c in p.conflicts:
            for v in c.values:
                assert v.source_id in sources
        for x in p.permits + p.litigation:
            assert x.source_id in sources


def test_no_excluded_or_banned_sources(sources):
    for s in sources.values():
        cat = classify(s["url"])[0]
        assert cat == "tier", f"{s['id']} uses a {cat} domain: {s['url']}"


def test_excerpts_short():
    for s in read_jsonl(SOURCES, Source):
        if s.evidence_excerpt:
            assert len(s.evidence_excerpt.split()) < 30, s.id
    for s in load("sources.json")["sources"].values():
        if s.get("evidence_excerpt"):
            assert len(s["evidence_excerpt"].split()) < 15, s["id"]


def test_coordinates_inside_stated_state(projects):
    bad = [(p.id, p.name, p.state) for p in projects
           if p.lat is not None and p.state and not geo.in_state(p.lat, p.lon, p.state, tolerance_m=2000)]
    assert not bad, bad[:10]


def test_county_fips_matches_state(projects):
    from tracker.geocode import USPS
    for p in projects:
        if p.county_fips and p.state:
            assert p.county_fips[:2] == USPS[p.state], (p.id, p.county_fips, p.state)


def test_no_future_actual_dates(projects, manifest):
    asof = datetime.fromisoformat(manifest["data_as_of"]).date()
    for p in projects:
        for f in ("announced_date", "application_date", "approval_date", "construction_start_date",
                  "construction_end_date"):
            v = getattr(p, f)
            if v and not getattr(p, f"{f}_is_expected"):
                assert v <= asof, (p.id, f, v)
        for f in ("decision_date", "cost_announced_date", "status_as_of", "last_verified"):
            v = getattr(p, f)
            if isinstance(v, datetime):
                v = v.date()
            if v:
                assert v <= asof, (p.id, f, v)


def _dist(a: Project, b: Project) -> float:
    la1, lo1, la2, lo2 = map(math.radians, (a.lat, a.lon, b.lat, b.lon))
    h = math.sin((la2 - la1) / 2) ** 2 + math.cos(la1) * math.cos(la2) * math.sin((lo2 - lo1) / 2) ** 2
    return 2 * 6371000 * math.asin(math.sqrt(h))


def _org(p: Project) -> str:
    return re.sub(r"[^a-z0-9]", "", (p.developer or p.operator or p.owner or "").lower())


def test_no_duplicates_within_500m_same_developer(projects):
    """Precise locations only; records already flagged for human review are allowed."""
    live = [p for p in projects if p.status != "stopped" and not p.location_approximate and _org(p)]
    dup = []
    for i, a in enumerate(live):
        for b in live[i + 1:]:
            if abs(a.lat - b.lat) > 0.01 or abs(a.lon - b.lon) > 0.01:
                continue
            if _org(a) == _org(b) and a.status == b.status and _dist(a, b) < 500:
                flagged = any(f.endswith(b.id) for f in a.review_flags) or any(f.endswith(a.id) for f in b.review_flags)
                if not flagged:
                    dup.append((a.id, b.id, a.name, b.name, round(_dist(a, b))))
    assert not dup, dup[:10]


def test_stats_equal_sums_and_stopped_excluded(projects, manifest):
    states = load("states.json")["states"]
    us = states["US"]
    asof = datetime.fromisoformat(manifest["data_as_of"]).date()
    for st in ["operating", "under_construction", "planned", "stopped"]:
        assert us["counts"][st] == sum(1 for p in projects if p.status == st)
        assert us["counts"][st] == sum(states[s]["counts"][st] for s in STATE_NAME)
    live = [p for p in projects if p.status != "stopped"]
    mw = sum(mw_of(p) for p in live if mw_of(p) is not None)
    assert abs(us["mw_total"] - mw) < 1e-6
    pipe = [p for p in projects if p.status in PIPELINE]
    assert us["pipeline_count"] == len(pipe)
    assert abs(us["cost_disclosed_usd"] - sum(p.cost_disclosed_usd or 0 for p in pipe)) < 1
    stopped = [p for p in projects if p.status == "stopped"]
    assert us["counts"]["stopped_last_12m"] == sum(
        1 for p in stopped if p.decision_date and (asof - p.decision_date).days <= 365)


def test_disclosed_and_estimated_cost_kept_apart(projects):
    for p in projects:
        if p.cost_estimate_usd is not None:
            assert p.cost_estimate_by, p.id
        if p.cost_disclosed_usd is not None:
            assert p.cost_basis or p.field_sources.get("cost_disclosed_usd"), p.id


def test_attribution_present(manifest):
    text = " ".join(a["text"] for a in manifest["attribution"])
    assert "OpenStreetMap" in text and "ODbL" in text and "Epoch AI" in text and "CC BY" in text


def test_risk_only_on_pipeline_and_fully_evidenced(projects, sources):
    for p in projects:
        if p.status not in PIPELINE:
            assert p.risk_score is None and p.risk_tier is None and not p.risk_components, p.id
            continue
        assert p.risk_score is not None and 0 <= p.risk_score <= 100, p.id
        assert p.data_completeness is not None and 0 <= p.data_completeness <= 1
        for c in p.risk_components:
            assert c.evidence_source_ids, (p.id, c.factor)
            assert all(s in sources for s in c.evidence_source_ids), (p.id, c.factor)
        total = sum(c.points for c in p.risk_components)
        assert abs(max(0, min(100, total)) - p.risk_score) < 0.11, (p.id, total, p.risk_score)


def test_policies_are_sourced(sources):
    pol = load("policies.json")
    for usps, st in pol["state_policy"]["states"].items():
        assert usps in STATE_NAME and st["status"] in pol["state_policy"]["status_values"]
        if st["status"] != "none_known":
            assert st["source_ids"], usps
        for a in st["actions"]:
            assert a["source_ids"] and all(s in sources for s in a["source_ids"]), a["id"]
    ids = {x["id"] for x in pol["local"]}
    for x in pol["local"]:
        assert x["source_ids"] and all(s in sources for s in x["source_ids"]), x["id"]
    for p in load("projects.json")["projects"]:
        assert set(p.get("local_moratorium_ids", [])) <= ids


def test_map_elements_a_person_ruled_out_are_not_on_the_site():
    from tracker.config import CONFIG, excluded_map_keys
    entries = yaml.safe_load((CONFIG / "map_exclusions.yaml").read_text(encoding="utf-8"))["elements"]
    assert all(re.fullmatch(r"(node|way|relation)/\d+", e["element"]) and e["reason"] and e["decided"] for e in entries)
    excluded = excluded_map_keys()
    assert {"osm:node/8641856300", "pnnl:point/8641856300"} <= excluded
    rows = [json.loads(line) for line in (MASTER / "projects.jsonl").read_text(encoding="utf-8").splitlines()]
    assert not [p["id"] for p in rows if set(p["dataset_keys"]) & excluded]
