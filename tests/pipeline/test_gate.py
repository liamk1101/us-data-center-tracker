"""Verification gate: deterministic checks, no network (fetch=False or a fake client)."""

from datetime import date

import pytest

from tracker.verify import gate
from tracker.verify import textmatch as tm


def ch(field, value, excerpt, url="https://www.example-county.gov/agenda.pdf", pub=date(2026, 3, 4), target="new:x"):
    return gate.Change(id=f"c-{field}-{value}-{url}", target=target, field=field, value=value, url=url,
                       publisher="Example County", title="Agenda", pub_date=pub, excerpt=excerpt)


class FakeResp:
    def __init__(self, text):
        self.text, self.content = text, text.encode()
        self.headers = {"content-type": "text/html"}

    def raise_for_status(self):
        pass


@pytest.fixture
def fake_page(monkeypatch):
    pages = {}
    monkeypatch.setattr(gate.net, "get", lambda url, client, **kw: FakeResp(pages[url]))
    return pages


def test_classify_tiers_and_exclusions():
    assert gate.classify("https://www.loudoun.gov/x")[:2] == ("tier", 1)
    assert gate.classify("https://efts.sec.gov/x")[:2] == ("tier", 1)
    assert gate.classify("https://epoch.ai/data")[:2] == ("tier", 2)
    assert gate.classify("https://www.utilitydive.com/news/x")[0:3] == ("tier", 3, "barred")
    assert gate.classify("https://programs.com/x")[0] == "excluded"
    assert gate.classify("https://www.datacentermap.com/x")[0] == "excluded"
    assert gate.classify("https://en.wikipedia.org/wiki/X")[0] == "banned"
    assert gate.classify("https://www.datacenterfights.com/x")[0] == "lead_only"
    assert gate.classify("https://random-blog.example.com/x")[0] == "unlisted"


def test_numbers_and_dates_must_be_in_excerpt():
    assert tm.number_in(4e9, "a $4 billion campus")
    assert tm.number_in(4e9, "the $4.0 billion project")
    assert not tm.number_in(3e9, "a $4 billion campus")
    assert tm.number_in(300, "up to 300 megawatts")
    assert not tm.number_in(30, "up to 300 megawatts")
    assert tm.date_in(date(2025, 11, 18), "On November 18, 2025, the council voted")[0]
    assert tm.date_in(date(2025, 11, 18), "voted 11/18/2025 to deny")[0]
    assert not tm.date_in(date(2025, 11, 19), "On November 18, 2025, the council voted")[0]
    ok, note = tm.date_in(date(2026, 3, 4), "on March 4 the board denied", pub_date=date(2026, 3, 5))
    assert ok and note


def test_gate_rejects_fabricated_excerpt(fake_page):
    url = "https://www.example-county.gov/minutes.html"
    fake_page[url] = "<html><body>The Board of Supervisors denied the rezoning request 5-0.</body></html>"
    vd = gate.verify([ch("status", "stopped", "The Board approved the data center rezoning 5-0.", url=url)], client=object())[0]
    assert not vd.ok and "not found on the source page" in vd.reason


def test_gate_accepts_real_excerpt_tier1(fake_page):
    url = "https://www.example-county.gov/minutes.html"
    fake_page[url] = "<p>The Board of Supervisors  denied the rezoning\nrequest 5–0.</p>"
    vd = gate.verify([ch("status", "stopped", "The Board of Supervisors denied the rezoning request 5-0.", url=url)], client=object())[0]
    assert vd.ok and vd.tier == 1


def test_gate_rejects_number_not_in_excerpt(fake_page):
    url = "https://www.example-county.gov/m.html"
    fake_page[url] = "a $4 billion campus"
    vd = gate.verify([ch("cost_disclosed_usd", 3e9, "a $4 billion campus", url=url)], client=object())[0]
    assert not vd.ok and "not found in excerpt" in vd.reason


def test_gate_rejects_excluded_banned_unlisted():
    for url in ("https://programs.com/a", "https://en.wikipedia.org/wiki/A", "https://unknown-news.example.org/a"):
        vd = gate.verify([ch("name", "Project A", "Project A is a data center", url=url)], fetch=False)[0]
        assert not vd.ok and not vd.pending_human


def test_barred_publisher_goes_to_human_queue_and_is_never_fetched(monkeypatch):
    def boom(*a, **k):
        raise AssertionError("must not fetch a barred publisher")
    monkeypatch.setattr(gate.net, "get", boom)
    vd = gate.verify([ch("name", "Project A", "Project A is a data center", url="https://www.utilitydive.com/news/a")], client=object())[0]
    assert not vd.ok and vd.pending_human


def test_barred_publisher_released_when_corroborated(fake_page):
    url = "https://www.example-county.gov/a.html"
    fake_page[url] = "Project A is a data center proposed by Acme."
    out = gate.verify([
        ch("name", "Project A", "Project A is a data center", url="https://www.utilitydive.com/news/a"),
        ch("name", "Project A", "Project A is a data center proposed by Acme.", url=url),
    ], client=object())
    assert out[1].ok
    assert not out[0].pending_human and not out[0].ok


def test_stopped_needs_tier1_or_two_independent(fake_page):
    a, b = "https://epoch.ai/a", "https://data.msdlive.org/b"
    fake_page[a] = "The project was cancelled in 2026."
    fake_page[b] = "The project was cancelled in 2026."
    one = gate.verify([ch("status", "stopped", "The project was cancelled in 2026.", url=a)], client=object())[0]
    assert not one.ok and "Tier 1" in one.reason
    two = gate.verify([ch("status", "stopped", "The project was cancelled in 2026.", url=a),
                       ch("status", "stopped", "The project was cancelled in 2026.", url=b)], client=object())
    assert all(v.ok for v in two)


def test_excerpt_length_limit():
    long = " ".join(["word"] * 30)
    vd = gate.verify([ch("name", "word", long)], fetch=False)[0]
    assert not vd.ok and "30 words" in vd.reason


def test_robots_disallowed_goes_to_human_queue(monkeypatch):
    def deny(url, client, **kw):
        raise PermissionError("robots.txt disallows " + url)
    monkeypatch.setattr(gate.net, "get", deny)
    vd = gate.verify([ch("name", "Project A", "Project A is a data center", url="https://www.example-county.gov/x")], client=object())[0]
    assert not vd.ok and vd.pending_human and "robots.txt" in vd.reason
