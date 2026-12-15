"""Verification gate: deterministic checks, no network (fetch=False or a fake client)."""

from datetime import date

import pytest

from tracker.verify import gate
from tracker.verify import textmatch as tm


def ch(field, value, excerpt, url="https://www.example-county.gov/agenda.pdf", pub=date(2026, 3, 4), target="new:x",
       expected=False):
    return gate.Change(id=f"c-{field}-{value}-{url}", target=target, field=field, value=value, url=url,
                       publisher="Example County", title="Agenda", pub_date=pub, excerpt=excerpt, expected=expected)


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
    for gov in ("https://pub.njleg.state.nj.us/x", "https://www.co.armstrong.tx.us/x", "https://www.spotsylvania.va.us/x",
                "https://www.putnamcountyga.us/x"):
        assert gate.classify(gov)[:2] == ("tier", 1), gov
    for private in ("https://www.multistate.us/x", "https://dcmap.us/x", "https://state-news.us/x"):
        assert gate.classify(private)[0] == "unlisted", private      # anyone can register a plain .us name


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
    # Plausible wording, but not what the page says.
    vd = gate.verify([ch("status", "stopped", "The Board of Supervisors denied the data center rezoning 4-1.", url=url)], client=object())[0]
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


def test_month_and_year_dates_and_expected_flag():
    today = date(2026, 12, 14)
    ok = lambda c: gate.check_value(c, today)[0]
    # Year-only and month-only dates need only what they state.
    assert ok(ch("construction_end_date", "2028", "Completion is expected in 2028.", expected=True))
    assert ok(ch("construction_start_date", "2027-03", "Construction is slated to begin in March 2027.", expected=True))
    assert not ok(ch("construction_end_date", "2029", "Completion is expected in 2028.", expected=True))
    # A future date must be marked expected, and an expected date needs forward-looking wording.
    assert not ok(ch("construction_end_date", "2028", "Completion is expected in 2028."))
    assert not ok(ch("construction_end_date", "2028", "The campus opened in 2028.", expected=True))
    assert not ok(ch("decision_date", "2026-11-09", "Denied on Nov. 9, 2026.", expected=True))   # not expectable
    assert gate.parse_date_value("2028") == (date(2028, 1, 1), "year")
    assert gate.parse_date_value("2028-03") == (date(2028, 3, 1), "month")


def test_enum_values_need_supporting_wording():
    ok = lambda c: gate.check_value(c)[0]
    assert ok(ch("status", "under_construction", "Crews broke ground on the first building in June."))
    assert not ok(ch("status", "under_construction", "The council will hear the rezoning request in June."))
    assert ok(ch("status", "planned", "The developer proposed a 300-acre campus."))
    assert not ok(ch("status", "building", "The developer proposed a 300-acre campus."))
    assert ok(ch("zoning_path", "rezoning", "The applicant seeks to rezone 300 acres to industrial."))
    assert not ok(ch("zoning_path", "unknown", "The applicant seeks to rezone 300 acres."))
    assert ok(ch("state", "TX", "a data center campus near Abilene, Texas"))
    assert not ok(ch("state", "TX", "a data center campus near Abilene"))
    assert not ok(ch("lat", 32.4, "32.4 degrees"))           # coordinates are never proposed


def test_earlier_accepted_fact_corroborates(fake_page):
    url = "https://www.example-county.gov/m.html"
    fake_page[url] = "WVIA: council denied the project"
    new = ch("status", "stopped", "council denied the project", url="https://www.wvia.org/news/x")
    prior = gate.Verdict(change=ch("status", "stopped", "board denied it", url=url), ok=True, tier=1,
                         domain="example-county.gov")
    vd = gate.apply_corroboration([gate.Verdict(change=new, ok=True, tier=3, domain="wvia.org")], [prior])[0]
    assert vd.ok
    vd = gate.apply_corroboration([gate.Verdict(change=new, ok=True, tier=3, domain="wvia.org")], [])[0]
    assert not vd.ok and vd.pending_human


def test_fetch_rules_follow_the_allowlist(tmp_path, monkeypatch):
    from tracker import lookup
    monkeypatch.setattr(lookup, "TERMS_DIR", tmp_path)
    assert not lookup._rules("https://programs.com/x", False)[0]                       # excluded
    assert not lookup._rules("https://en.wikipedia.org/wiki/X", False)[0]              # banned
    assert not lookup._rules("https://www.utilitydive.com/news/x", False)[0]           # barred
    assert not lookup._rules("https://news.example-paper.com/story", False)[0]         # unlisted
    assert lookup._rules("https://news.example-paper.com/terms-of-use", True)[0]       # its terms page only
    assert not lookup._rules("https://news.example-paper.com/story", True)[0]
    assert lookup._rules("https://www.loudoun.gov/agenda", False)[0]                   # Tier 1 suffix
    (tmp_path / "example-paper.com.json").write_text('{"automated_access": "allowed", "tier": 3}')
    assert lookup._rules("https://news.example-paper.com/story", False)[0]             # terms checked
    (tmp_path / "example-paper.com.json").write_text('{"automated_access": "barred", "tier": 3}')
    assert not lookup._rules("https://news.example-paper.com/story", False)[0]


def test_list_values_are_checked_item_by_item():
    ok = lambda c: gate.check_value(c)[0]
    assert ok(ch("aliases", ["Project Flyer"], "the data center known as Project Flyer"))
    assert not ok(ch("aliases", ["Project Flyer", "Project Galaxy"], "the data center known as Project Flyer"))
    assert not ok(ch("developer", ["Panattoni"], "Panattoni is the developer"))


def test_number_forms_seen_in_county_documents():
    from tracker.verify import textmatch as tm
    assert tm.number_in(680000, "about 0.68 million square feet")
    assert tm.number_in(12.1, "zoned 12.10 acres")
    assert tm.number_in(680000, "a total of 680,000, plus parking")
    assert not tm.number_in(680, "a total of 680,000 sq ft")
    assert tm.number_in(3e9, "a three billion dollar campus")
    from datetime import date
    assert tm.date_in(date(2025, 6, 9), "approved June 09, 2025")[0]
    assert tm.date_in(date(2026, 10, 27), "this 27th day of October, 2026")[0]


def test_policy_targets_have_their_own_fields_and_wording_checks():
    def ok(c):
        return gate.check_value(c, date(2026, 12, 14))[0]
    tx, oh = "policy:TX:test-pledge", "local:OH:test-ban"
    assert ok(ch("policy_type", "pledged_pause", "The governor-elect promised a moratorium on new data centers", target=tx))
    assert not ok(ch("policy_type", "pledged_pause", "The governor-elect discussed data centers", target=tx))
    assert ok(ch("policy_type", "conditional_moratorium_pledged", "a moratorium until lawmakers pass protections", target=tx))
    assert not ok(ch("policy_type", "tax_incentive_pause", "a moratorium until lawmakers pass protections", target=tx))
    assert ok(ch("policy_type", "ban", "Council voted to prohibit data centers", target=oh))
    assert not ok(ch("policy_type", "moratorium", "Council voted to prohibit data centers", target=oh))
    assert not ok(ch("policy_type", "pledged_pause", "promised a moratorium", target=oh))        # state type, local target
    assert not ok(ch("policy_type", "ban", "Council voted to prohibit data centers", target="local:Ohio:x"))
    assert not ok(ch("status", "planned", "a planned moratorium", target=tx))                     # project field
    assert not ok(ch("policy_type", "ban", "Council voted to prohibit data centers"))             # policy field, project target
    assert ok(ch("state", "TX", "Texas governor-elect", target=tx))
    assert not ok(ch("state", "OH", "Ohio governor-elect", target=tx))


def test_policy_dates_durations_and_exemptions():
    def ok(c):
        return gate.check_value(c, date(2026, 12, 14))[0]
    t = "local:MI:test-moratorium"
    assert ok(ch("end_date", "2027-04", "a moratorium that runs until April 2027", target=t))
    assert not ok(ch("end_date", "2027-05", "a moratorium that runs until April 2027", target=t))
    assert ok(ch("duration", "one year", "adopted a one-year moratorium", target=t))
    assert ok(ch("duration", "12 months", "adopted a twelve-month moratorium", target=t))
    assert not ok(ch("duration", "180 days", "adopted a one-year moratorium", target=t))
    assert ok(ch("exemption", "pending_applications", "does not affect applications already filed", target=t))
    assert not ok(ch("exemption", "under_construction", "does not affect applications already filed", target=t))
    assert gate.duration_days("180-day") == 180 and gate.duration_days("six months") == 183
    assert gate.duration_days("indefinite") is None
    e = "approved extending the 30-day moratorium on data centers for an additional 180 days"
    assert ok(ch("duration", "30 days plus 180 days", e, target=t)) and gate.duration_days("30 days plus 180 days") == 210
    assert not ok(ch("duration", "30 days plus 90 days", e, target=t))
    assert ok(ch("start_date", "2026-09-22", "voted at its Sept. 22 meeting to impose a moratorium", target=t, pub=date(2026, 10, 6)))
    assert ok(ch("exemption", "by_right_projects", "does not impact applications subject to administrative processes", target=t))
    assert not ok(ch("exemption", "by_right_projects", "applies to all data center applications", target=t))


def test_state_policy_needs_tier1_or_two_sources():
    def vd(url, tier, field="policy_type", target="policy:TX:test"):
        c = ch(field, "pledged_pause", "x", url=url, target=target)
        return gate.Verdict(change=c, ok=True, tier=tier, domain=gate.host_of(url))
    one = gate.apply_corroboration([vd("https://a.com/1", 3)])
    assert not one[0].ok and one[0].pending_human
    assert all(v.ok for v in gate.apply_corroboration([vd("https://a.com/1", 3), vd("https://b.com/1", 3)]))
    assert gate.apply_corroboration([vd("https://gov.texas.gov/1", 1)])[0].ok
    assert gate.apply_corroboration([vd("https://a.com/1", 3, target="local:OH:test")])[0].ok


def test_fact_date_must_be_stated_and_not_after_publication():
    c = ch("officials_opposed", True, "The board voted 6-0 on Oct. 30 to oppose the plan", pub=date(2026, 11, 10))
    c.fact_date = date(2026, 10, 30)
    assert gate.check_value(c, date(2026, 12, 14))[0]
    c.fact_date = date(2026, 10, 29)
    assert not gate.check_value(c, date(2026, 12, 14))[0]
    c.date_excerpt = "At its meeting October 29, 2026"
    assert gate.check_value(c, date(2026, 12, 14))[0]


def test_undisclosed_end_user_needs_wording():
    def ok(e):
        return gate.check_value(ch("end_user_disclosed", False, e), date(2026, 12, 14))[0]
    assert ok("The developer has not named a tenant for the campus")
    assert ok("The end user was not disclosed")
    assert not ok("The county announced a company campus")
    assert not gate.check_value(ch("end_user_disclosed", True, "The tenant is Meta"), date(2026, 12, 14))[0]
