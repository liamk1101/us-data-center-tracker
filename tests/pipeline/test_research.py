"""Research facts: gate verdicts are stored, and the overlay builds a sourced record from them."""

from __future__ import annotations

import json
from datetime import date

import pytest

from tracker import research, store
from tracker.models import fact_fields
from tracker.store import SourceRegistry
from tracker.verify import gate


@pytest.fixture
def tmp_master(tmp_path, monkeypatch):
    monkeypatch.setattr(store, "SOURCES", tmp_path / "sources.jsonl")
    monkeypatch.setattr(research, "RESEARCH_FACTS", tmp_path / "research_facts.jsonl")
    monkeypatch.setattr(research, "PENDING", tmp_path / "pending.json")
    monkeypatch.setattr(research, "REJECTED", tmp_path / "rejected.json")
    return tmp_path


def doc(facts):
    return {"projects": [{"key": "test-project", "facts": facts}]}


def fact(field, value, excerpt, url="https://www.example-county.gov/minutes.pdf", pub="2025-11-20"):
    return {"field": field, "value": value, "url": url, "publisher": "Example County", "title": "Minutes",
            "pub_date": pub, "evidence_excerpt": excerpt}


def ok(changes):
    return [gate.Verdict(change=c, ok=True, tier=1, domain=gate.host_of(c.url)) for c in changes]


def test_record_and_overlay(tmp_master):
    changes = research.changes_from_research(doc([
        fact("name", "Project Falcon", "the Project Falcon data center"),
        fact("status", "stopped", "Council denied the Project Falcon rezoning on November 18, 2025."),
        fact("decision_date", "2025-11-18", "Council denied the Project Falcon rezoning on November 18, 2025."),
        fact("state", "VA", "Loudoun County, Virginia"),
        fact("county", "Loudoun County", "Loudoun County, Virginia"),
        fact("municipality", "Leesburg", "a site near Leesburg"),
        fact("cost_disclosed_usd", 4e9, "a $4 billion campus", url="https://www.example-county.gov/a.pdf"),
        fact("cost_disclosed_usd", 3e9, "a $3 billion campus", url="https://www.example-state.gov/b.pdf"),
    ]))
    counts = research.record_verdicts(ok(changes))
    assert counts == {"accepted": 8}
    # idempotent
    research.record_verdicts(ok(changes))
    assert len(store.read_jsonl(research.RESEARCH_FACTS)) == 8

    reg = SourceRegistry()
    projects, _, notes = research.overlay([], reg)
    assert len(projects) == 1, notes
    p = projects[0]
    assert p.name == "Project Falcon" and p.status == "stopped" and p.decision_date == date(2025, 11, 18)
    assert p.location_approximate and p.location_precision == "municipality"
    assert p.state == "VA" and p.county_fips == "51107"
    for f in fact_fields(p):
        assert p.field_sources.get(f), f
    # conflicting costs: both kept, one displayed, "sources differ"
    assert [c.field for c in p.conflicts] == ["cost_disclosed_usd"]
    assert {v.value for v in p.conflicts[0].values} == {4e9, 3e9}


def test_incomplete_record_held_back(tmp_master):
    changes = research.changes_from_research(doc([fact("name", "Project Owl", "Project Owl")]))
    research.record_verdicts(ok(changes))
    projects, held, notes = research.overlay([], SourceRegistry())
    assert projects == [] and held and held[0]["key"] == "new:test-project"


def test_pending_and_rejected_are_not_applied(tmp_master):
    changes = research.changes_from_research(doc([
        fact("name", "Project Heron", "Project Heron", url="https://www.utilitydive.com/news/x"),
        fact("status", "stopped", "denied", url="https://programs.com/x"),
    ]))
    verdicts = gate.verify(changes, fetch=False)
    counts = research.record_verdicts(verdicts)
    assert counts == {"pending_human": 1, "rejected": 1}
    assert store.read_jsonl(research.RESEARCH_FACTS) == []
    assert len(json.loads(research.PENDING.read_text())) == 1
    assert len(json.loads(research.REJECTED.read_text())) == 1


def test_fact_for_a_research_record_by_id_joins_its_key(monkeypatch):
    monkeypatch.setattr(research, "read_jsonl", lambda *a, **k: [{"target": "new:owl"}, {"target": "dc-other"}])
    pid = research.stable_id("research:owl")
    got = research.changes_from_file({"changes": [
        {"target": t, "field": "name", "value": "Owl", "url": "https://x.gov/a"} for t in (pid, "dc-other", "new:owl")]})
    assert [c.target for c in got] == ["new:owl", "dc-other", "new:owl"]
