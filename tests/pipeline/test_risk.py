"""Risk engine and policy rules on made-up records (no network, no real projects)."""

from datetime import date, datetime, timezone

import pytest

from tracker import policies
from tracker.models import Litigation, Permit, Policy, Project, Source
from tracker.risk import engine

NOW = datetime(2026, 12, 14, tzinfo=timezone.utc)
AS_OF = date(2026, 12, 14)


def source(sid, pub=date(2026, 11, 1), tier=1):
    return Source(id=sid, url=f"https://x.gov/{sid}", publisher="X", title="t", pub_date=pub, retrieved_at=NOW, tier=tier)


SRC = {s: source(s) for s in ("s1", "s2", "s3", "pol", "ban", "cty")}
SRC["old"] = source("old", date(2024, 1, 5))


def proj(**kw) -> Project:
    d = dict(id="dc-a", lat=40.0, lon=-83.0, location_precision="county", state="OH", status="planned",
             county="Pickaway County", county_fips="39129")
    d |= kw
    skip = {"id", "lat", "lon"}
    fs = kw.pop("field_sources", None) or {k: ["s1"] for k in d if k not in skip}
    return Project.model_validate({**d, "field_sources": fs})


def pol(pid="policy:OH:x", policy_type="pledged_pause", **kw) -> Policy:
    level = "state" if pid.startswith("policy:") else "local"
    return Policy.model_validate({"id": pid, "level": level, "state": "OH", "policy_type": policy_type,
                                  "source_ids": ["pol"], **kw})


def points(r, factor):
    return next((c.points for c in r.components if c.factor == factor), None)


def score(p, pols=(), **kw):
    return engine.score(p, list(pols), SRC, AS_OF, **kw)


def test_only_pipeline_projects_are_scored():
    assert score(proj(status="operating")) is None
    assert score(proj(status="stopped")) is None
    assert score(proj()) is not None


def test_no_source_no_points():
    p = proj(officials_opposed=True)
    assert points(score(p), "opposing_resolution_or_officials") == 10
    p.field_sources.pop("officials_opposed")
    assert points(score(p), "opposing_resolution_or_officials") is None
    p.field_sources["officials_opposed"] = ["not-a-source"]
    assert points(score(p), "opposing_resolution_or_officials") is None


def test_unknown_inputs_score_zero_but_lower_completeness():
    bare = score(proj())
    assert bare.score == 0 and bare.tier == "low"
    assert bare.completeness < 0.5 and "power_status" in bare.unknown
    fuller = score(proj(power_status="secured", site_control="owned", end_user="Acme", zoning_path="by_right"))
    assert fuller.completeness > bare.completeness


def test_every_component_has_evidence_and_points_add_up():
    p = proj(officials_opposed=True, opposition_groups=["Neighbors United"], zoning_path="rezoning", stage="application_filed",
             end_user_disclosed=False, site_control="none", power_status="not_secured", prior_denial="denied in 2024",
             litigation=[Litigation(description="suit", status="pending", source_id="s2")])
    r = score(p, [pol(), pol("local:OH:b", "ban", jurisdiction="Pickaway County", fips="39129", county_fips="39129")])
    assert all(c.evidence_source_ids for c in r.components)
    assert sum(c.points for c in r.components) == pytest.approx(r.score)
    by_group = {}
    for c in r.components:
        by_group[c.group] = by_group.get(c.group, 0) + c.points
    assert by_group["local"] == 30 and by_group["opposition_legal"] == 20      # capped
    assert "group maximum" in next(c.note for c in r.components if c.factor == "discretionary_approval_not_granted")
    assert r.tier == "critical"


def test_state_points_halved_with_permits_and_power():
    p = proj(power_status="secured", permits=[Permit(type="air permit", agency="Ohio EPA", status="issued", source_id="s2")])
    assert points(score(p, [pol()]), "pause_pledged_by_governor") == 7.5
    p.permits.append(Permit(type="air permit", agency="Ohio EPA", status="proposed", source_id="s2"))
    assert points(score(p, [pol()]), "pause_pledged_by_governor") == 15      # one still pending
    p.permits = [Permit(type="grading permit", agency="City of Sidney", status="issued", source_id="s2")]
    assert points(score(p, [pol()]), "pause_pledged_by_governor") == 15      # not a state permit


def test_state_policy_scope():
    assert points(score(proj(), [pol(active=False)]), "pause_pledged_by_governor") is None
    big = pol("policy:OH:big", "existing_pause", min_mw=100)
    assert points(score(proj(mw_facility=300), [big]), "existing_state_pause_applies") == 20
    assert points(score(proj(mw_facility=50), [big]), "existing_state_pause_applies") is None
    r = score(proj(), [big])                                                  # size unknown: cannot tell
    assert points(r, "existing_state_pause_applies") is None and "state_policy" in r.unknown
    ex = pol(exemption=["approved_projects"])
    assert points(score(proj(stage="approved"), [ex]), "pause_pledged_by_governor") is None
    assert points(score(proj(stage="application_filed"), [ex]), "pause_pledged_by_governor") == 15


def local(kind="moratorium", jur="Pickaway County", **kw):
    d = {"jurisdiction": jur, "county_fips": "39129", **({"fips": "39129"} if "County" in jur else {})} | kw
    return pol("local:OH:t", kind, **d)


def test_local_restriction_whose_reach_depends_on_a_missing_fact_counts_at_the_lowest_reading():
    sized = local(min_mw=75)
    r = score(proj(), [sized])                                                  # size not stated
    assert points(r, "local_moratorium_active") is None and "local_policy" in r.unknown
    r = score(proj(mw_facility=20), [sized])                                    # too small to be covered
    assert points(r, "local_moratorium_active") is None and "local_policy" not in r.unknown
    assert points(score(proj(mw_facility=100), [sized]), "local_moratorium_active") == 20
    r = score(proj(stage="approved"), [local()])                                # approved, and the measure is silent on that
    assert points(r, "local_moratorium_grandfathered_or_exempt") == 8 and "local_policy" in r.unknown
    r = score(proj(stage="approved"), [local(exemption=["approved_projects"])])
    assert points(r, "local_moratorium_grandfathered_or_exempt") == 8 and "local_policy" not in r.unknown
    votes = local(exemption=["by_right_projects"])
    r = score(proj(), [votes])                                                  # zoning path not stated
    assert points(r, "local_moratorium_grandfathered_or_exempt") == 8 and "local_policy" in r.unknown
    r = score(proj(zoning_path="by_right"), [votes])
    assert points(r, "local_moratorium_grandfathered_or_exempt") == 8 and "local_policy" not in r.unknown
    r = score(proj(zoning_path="rezoning"), [votes])
    assert points(r, "local_moratorium_active") == 20 and "local_policy" not in r.unknown


def test_local_moratorium_coverage_and_exemption():
    assert points(score(proj(), [local()]), "local_moratorium_active") == 20
    r = score(proj(status="under_construction"), [local()])
    assert points(r, "local_moratorium_grandfathered_or_exempt") == 8 and points(r, "local_moratorium_active") is None
    filed = proj(stage="application_filed", application_date=date(2026, 1, 5))
    m = local(exemption=["pending_applications"], start_date=date(2026, 6, 1))
    assert points(score(filed, [m]), "local_moratorium_grandfathered_or_exempt") == 8
    late = proj(stage="application_filed", application_date=date(2026, 7, 5))
    assert points(score(late, [m]), "local_moratorium_active") == 20


def test_local_jurisdiction_matching():
    other = proj(county="Ross County", county_fips="39141")
    assert not engine.covers(local(), other)
    # A county's rule does not reach inside an incorporated city, which zones for itself.
    assert not engine.covers(local(), proj(municipality="Circleville"))
    assert engine.covers(local(), proj(municipality="Scioto Township"))
    twp = local(jur="Scioto Township")
    assert engine.covers(twp, proj(municipality="Scioto Twp."))
    assert not engine.covers(twp, proj(municipality="Scioto Twp.", county="Ross County", county_fips="39141"))
    assert not engine.covers(twp, proj())                                     # no municipality stated: not assumed


def test_discretionary_approval_and_milestones():
    f = "discretionary_approval_not_granted"
    assert points(score(proj(zoning_path="rezoning", stage="application_filed")), f) == 10
    assert points(score(proj(zoning_path="rezoning", stage="approved")), f) is None
    assert points(score(proj(zoning_path="rezoning")), f) is None             # progress unknown: no points
    assert "approval_status" in score(proj(zoning_path="rezoning")).unknown
    stale = proj(announced_date=date(2024, 1, 5), field_sources={k: ["old"] for k in ("status", "state", "county", "announced_date")})
    assert points(score(stale), "no_milestone_18_months") == 6


def test_resolved_litigation_is_not_pending():
    p = proj(litigation=[Litigation(description="neighbors' challenge dismissed", status="as described in source", source_id="s2")])
    assert points(score(p), "litigation_pending") is None
    p.litigation[0].description = "neighbors' challenge"
    assert points(score(p), "litigation_pending") == 8


def test_prior_stop_same_developer_same_county():
    gone = proj(id="dc-b", status="stopped", developer="Acme Digital LLC", decision_date=date(2026, 5, 1))
    mine = proj(developer="Acme Digital Holdings")
    assert points(score(mine, stopped=[gone]), "prior_denial_or_withdrawal") == 8
    assert points(score(proj(developer="Other Co"), stopped=[gone]), "prior_denial_or_withdrawal") is None


def test_mitigants_never_push_the_score_below_zero():
    p = proj(status="under_construction", power_status="energized", zoning_path="by_right")
    r = score(p)
    assert r.score == 0 and points(r, "under_construction_energization_confirmed") == -10


def fact(target, field, value, sid="pol", **kw):
    return {"id": f"{target}-{field}-{value}", "target": target, "field": field, "value": value, "source_id": sid,
            "applied_at": NOW.isoformat(), **kw}


def test_policy_build_dates_and_activity():
    t = "local:OH:t"
    base = [fact(t, "policy_type", "moratorium"), fact(t, "jurisdiction", "Pickaway County")]

    def active(*extra, on=AS_OF):
        return policies.build(base + list(extra), SRC, on)[0][0].active
    assert active()
    assert active(fact(t, "end_date", "2026-12"))                              # runs to the end of December
    assert not active(fact(t, "end_date", "2026-11"))
    assert not active(fact(t, "start_date", "2026-12-20"))
    started = fact(t, "start_date", "2026-01-10")
    assert active(started, fact(t, "duration", "one year"))
    assert not active(started, fact(t, "duration", "180 days"))
    assert active(started, fact(t, "duration", "180 days"), on=date(2026, 5, 1))
    unknown_start = fact(t, "duration", "one year")                            # began by the day it was read (2026-12-14)
    assert active(unknown_start) and not active(unknown_start, on=date(2028, 1, 1))
    ps, notes = policies.build([fact(t, "jurisdiction", "Pickaway County")], SRC, AS_OF)
    assert not ps and "no verified policy_type" in notes[0]


def test_state_layer_headline_is_the_strongest_active_action():
    facts = [fact("policy:OH:tax", "policy_type", "tax_incentive_pause"), fact("policy:OH:pledge", "policy_type", "pledged_pause")]
    layer = policies.state_layer(policies.build(facts, SRC, AS_OF)[0], {"KS": "2026-12-14"})
    assert layer["OH"]["status"] == "pledged_pause" and len(layer["OH"]["actions"]) == 2
    assert layer["KS"]["status"] == "none_known"
    assert "NV" not in layer                                                   # never searched: not "none known"


def test_backtest_excludes_hindsight():
    from tracker.risk import backtest
    cutoff = date(2026, 11, 9)
    srcs = {"before": source("before", date(2026, 10, 30)), "after": source("after", date(2026, 11, 10)),
            "undated": source("undated", None)}

    def kb(mode, sid, **kw):
        f = fact("new:x", kw.pop("field", "officials_opposed"), kw.pop("value", True), sid, **kw)
        return backtest.known_before(f, srcs, cutoff, mode, {})
    assert kb("published", "before") and kb("dated", "before")
    assert not kb("published", "after") and not kb("dated", "after")           # learned after, date unknown
    assert kb("dated", "after", fact_date="2026-10-30")                          # true before, reported after
    assert not kb("published", "after", fact_date="2026-10-30")
    assert not kb("dated", "after", fact_date="2026-11-09")                      # the decision day itself is out
    assert not kb("dated", "undated")
    assert kb("dated", "after", field="announced_date", value="2026-10-27")      # dated by its own value
    assert not kb("dated", "after", field="announced_date", value="2026")        # "2026" could be after


def test_backtest_without_a_decision_day_uses_the_first_report_of_the_outcome(monkeypatch):
    from tracker.risk import backtest
    srcs = [source("report", date(2026, 10, 28)), source("june", date(2026, 6, 3)), source("sameday", date(2026, 10, 28))]
    t = "new:x"
    facts = [fact(t, "state", "OH", "june"), fact(t, "county", "Pickaway County", "june"),
             fact(t, "status", "stopped", "report"), fact(t, "zoning_path", "rezoning", "june"),
             fact(t, "stage", "application_filed", "june"), fact(t, "officials_opposed", True, "sameday")]
    monkeypatch.setattr(backtest, "read_jsonl", lambda path, model=None: srcs if model else facts)
    monkeypatch.setattr(backtest, "CASES", [(t, "X"), ("new:y", "Y")])
    x, y = backtest.run()
    assert x.latest_possible and x.decision == date(2026, 10, 28)
    got = {c["factor"] for c in x.results["dated"]["components"]}
    assert got == {"discretionary_approval_not_granted"}                        # nothing learned that day or later
    assert "by 2026-10-28" in backtest.tables([x])
    assert y.error


def test_milestone_dates_read_fairly():
    f = "no_milestone_18_months"
    year_only = Source(**{**source("yr", date(2025, 1, 1)).model_dump(), "pub_date_precision": "year"})
    osm = Source(**{**source("osm").model_dump(), "publisher": "OpenStreetMap contributors", "kind": "dataset", "pub_date": None})
    epoch = Source(**{**source("ep").model_dump(), "publisher": "Epoch AI", "kind": "dataset", "pub_date": None})
    srcs = SRC | {"yr": year_only, "osm": osm, "ep": epoch}

    def pts(sid, **kw):
        p = proj(status="under_construction", field_sources={k: [sid] for k in ("status", "status_as_of")}
                 | {k: ["old"] for k in ("state", "county", "construction_start_date")}, **kw)
        return points(engine.score(p, [], srcs, AS_OF), f)
    assert pts("old", construction_start_date=date(2024, 1, 5)) == 6
    assert pts("yr", construction_start_date=date(2024, 1, 5)) is None                                 # "2025" is not Jan 1
    assert pts("ep", construction_start_date=date(2024, 1, 5), status_as_of=date(2026, 9, 1)) is None   # seen building
    assert pts("osm", construction_start_date=date(2024, 1, 5), status_as_of=date(2026, 12, 14)) == 6   # extract date
