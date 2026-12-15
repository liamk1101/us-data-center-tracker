"""Signals: headline classes, matching, flags, and that signals never touch a verified field."""

from __future__ import annotations

import pytest

from tracker.signals.common import classify_headline, clean_headline, norm_url, signal_id
from tracker.signals.match import Matcher


@pytest.mark.parametrize("text,expected", [
    ("Delhi Township board unanimously rejects $10B data center", "stop"),
    ("Developer withdraws application for Frederick County data center", "stop"),
    ("Developer pulls plug on data center in Archbald", "stop"),
    ("Council denies Project Blue, adopts moratorium", "stop"),
    ("Judge voids rezoning for Digital Gateway data center", "stop"),
    ("Data center proposal withdrawn after outcry", "stop"),
    ("Opponents of data center celebrate after project canceled", "stop"),
    ("Amazon no longer planning data center in Louisa County", "stop"),
    # Wanted, feared, pending or disputed: not a stop.
    ("Residents urge county to reject data center rezoning", "other"),
    ("Planning commission recommends denial of data center", "other"),
    ("Town could deny data center permit next week", "other"),
    ("Board to consider denying data center", "other"),
    ("Data center developer appeals Archbald borough denial", "other"),
    ("Why the data center was rejected", "other"),
    ("Project Pegasus landowner sues to block Coweta data center vote", "other"),
    ("Nscale denies eyeing Monarch data center campus site sale", "other"),
    ("States, Congress Force Big Tech To Abandon AI Data Center Secrecy Agreements", "other"),
    ("Council denies rezoning for data center", "stop"),
    ("Anthropic data center provider Nscale pauses $69B West Virginia project", "stop"),
    ("Town of Wallace pauses approvals for data centers, crypto mining", "policy"),
    ("County pauses new data center project applications", "policy"),
    ("Patriots owner Robert Kraft's data center plan sparks revolt: 'Kill it now'", "other"),
    ("Dyer County commissioners vote against proposed data center regulations", "policy"),
    ("Dyer County commissioners reject proposed data center zoning resolution", "policy"),
    # Rejecting a restriction is policy news, not a stopped project.
    ("County rejects data center moratorium", "policy"),
    ("Pawhuska Data Center Moratorium Extended a Year", "policy"),
    ("Aurora City Council passes data center moratorium through 2027", "policy"),
    ("Supervisors approve data center rezoning in Louisa County", "approval"),
    ("Google breaks ground on $1B data center in Georgia", "construction"),
    ("Columbia Planning and Zoning to vote on possible data center site", "other"),
])
def test_headline_class(text, expected):
    assert classify_headline(text) == expected


def test_headline_cleanup_and_one_id_per_article():
    assert clean_headline("How much power do data centers use ? The state doesnt know , report finds | News") == \
        "How much power do data centers use? The state doesnt know, report finds"
    a = "https://www.example.com/news/story/?utm_source=x&id=4"
    assert norm_url(a) == "https://example.com/news/story?id=4"
    assert signal_id(a) == signal_id("http://example.com/news/story?id=4")


def project(pid, state, status="planned", **kw):
    return {"id": pid, "state": state, "status": status, **kw}


TRACKED = [
    project("dc-blue", "AZ", name="Project Blue", developer="Beale Infrastructure", county="Pima County"),
    project("dc-sidney", "OH", name="Amazon Sidney campus", operator="Amazon Web Services", municipality="Sidney", county="Shelby County"),
    project("dc-warren", "OH", developer="Example Power LLC", municipality="Warren", county="Trumbull County"),
    project("dc-warrenco", "OH", county="Warren County"),
    project("dc-gooch", "VA", name="Tuckahoe Creek campus", county="Goochland County"),
    project("dc-arch1", "PA", name="Wildcat Hollow", municipality="Archbald Borough", county="Lackawanna County"),
    project("dc-arch2", "PA", name="Coal Ridge", municipality="Archbald Borough", county="Lackawanna County"),
    project("dc-claude", "TX", name="Goodnight", municipality="Claude", county="Armstrong County"),
    project("dc-center", "PA", name="Homer Redevelopment", developer="Knighthead", municipality="Center Township", county="Indiana County"),
    project("dc-meta", "OH", developer="Meta", municipality="Bowling Green", county="Wood County"),
    project("dc-open", "VA", status="operating", name="Old Dominion Vault", county="Goochland County"),
]


@pytest.mark.parametrize("text,states,ids,confidence", [
    ("Pima County supervisors clash over Project Blue data center", {"AZ"}, ["dc-blue"], 0.95),
    ("Sidney council rejects Amazon data center", {"OH"}, ["dc-sidney"], 0.85),
    ("Goochland County rejects data center", {"VA"}, ["dc-gooch"], 0.60),
    ("Goochland supervisors reject data center", {"VA"}, ["dc-gooch"], 0.60),
    ("Warren County residents fight data center", {"OH"}, ["dc-warrenco"], 0.60),         # the county, not the city of Warren
    ("Warren council rejects data center", {"OH"}, ["dc-warren"], 0.70),
    ("Goochland County rejects data center", {"VA", "OH"}, ["dc-gooch"], 0.50),           # state unclear: too weak for a flag
    ("Archbald council denies data center", {"PA"}, [], None),                            # two projects there: none is picked
    ("Anthropic's Claude will run in new data center", {"TX"}, [], None),                 # not the town of Claude
    ("Data center company proposes giving $125M to Pennsylvania community", {"PA"}, [], None),   # "Center" Township
    ("Center Township approves data center", {"PA"}, ["dc-center"], 0.70),
    ("Google, Microsoft, Meta data center emissions vary", {"OH"}, [], None),             # state not in the headline
    ("Meta plans second Ohio data center", {"OH"}, ["dc-meta"], 0.50),
    ("Project Blue hiring for new library", {"AZ"}, [], None),                            # no data center context
    ("Goochland County opens new school", {"VA"}, [], None),
])
def test_matching(text, states, ids, confidence):
    m = Matcher(TRACKED).match(text, states)
    assert (m.project_ids, m.confidence) == (ids, confidence)


def test_shared_place_is_recorded_without_picking_a_project():
    m = Matcher(TRACKED).match("Archbald council denies data center", {"PA"})
    assert m.place == "Archbald Borough, PA" and "2 tracked projects" in m.rule


# --- Government pages --------------------------------------------------------------------------------------

from tracker.signals import watch  # noqa: E402


PAGE = {"id": "oh-sidney", "url": "https://www.sidneyoh.com/agendas", "state": "OH", "jurisdiction": "Sidney, OH", "municipality": "Sidney",
        "county": "Shelby County", "publisher": "City of Sidney, Ohio", "title": "Agendas", "kind": "local_agendas"}


def cls(text, page=PAGE):
    near, m = watch.inspect(text, page, Matcher(TRACKED))
    return (watch.class_of(near) if near else None), m.project_ids, m.confidence


def test_minutes_naming_the_company_and_a_denial():
    assert cls("Case 26-14, Amazon Web Services data center. Motion to deny carried 5-0. The application was denied.")[1:] == (["dc-sidney"], 0.85)
    assert cls("The Amazon Web Services data center application was denied 5-0.")[0] == "stop"


def test_another_applicants_denial_does_not_count():
    text = "The car wash rezoning was denied. " + "Filler text for other business on the agenda. " * 12 + \
        "Item 9: presentation on the Amazon Web Services data center."
    assert cls(text)[0] == "other"


def test_public_comment_against_a_project_is_not_a_stop():
    assert cls("Residents asked that the Amazon data center application be denied.")[0] == "other"


def test_document_without_a_data_center_raises_nothing():
    assert cls("The sidewalk contract was approved.") == (None, [], None)


def test_change_detection(monkeypatch):
    pages = {PAGE["url"]: ("Agendas", [["Dec 1 agenda", "https://www.sidneyoh.com/d/1.pdf"]])}
    docs = {"https://www.sidneyoh.com/d/2.pdf": "The Amazon Web Services data center application was denied 5-0.",
            "https://www.sidneyoh.com/d/3.pdf": "Sidewalk contract approved."}

    def fetch(url, **kw):
        if url in pages:
            return True, "", pages[url][0]
        return (True, "", docs[url]) if url in docs else (False, "HTTP 404", "")
    monkeypatch.setattr(watch.lookup, "fetch", fetch)
    monkeypatch.setattr(watch.lookup, "cached_links", lambda url: pages[url][1])
    m, state = Matcher(TRACKED), {}
    assert watch.run([PAGE], None, m, state).baseline == ["oh-sidney"]          # the first read raises nothing
    before = str(state)
    r = watch.run([PAGE], None, m, state)
    assert not r.hits and not r.changed and str(state) == before                # no change, no new state
    pages[PAGE["url"]][1].append(["Dec 8 minutes", "https://www.sidneyoh.com/d/2.pdf"])
    r = watch.run([PAGE], None, m, state)
    assert [(h.url, h.keyword_class, h.match.project_ids) for h in r.hits] == [("https://www.sidneyoh.com/d/2.pdf", "stop", ["dc-sidney"])]
    pages[PAGE["url"]][1].append(["Sidewalks", "https://www.sidneyoh.com/d/3.pdf"])
    r = watch.run([PAGE], None, m, state)
    assert not r.hits and r.changed == ["oh-sidney"]                            # counted, not a signal
    assert not watch.run([PAGE], None, m, state).changed


# --- The "Possible stop: unverified" flag -------------------------------------------------------------------

from datetime import date, datetime, timezone  # noqa: E402

from tracker.signals import store  # noqa: E402
from tracker.signals.common import Signal  # noqa: E402

NOW = datetime(2026, 12, 15, 12, tzinfo=timezone.utc)


def sig(n, domain="a.com", day=14, headline=None, cls="stop", tier=3, pid="dc-blue", conf=0.95, kind="news", **kw):
    return Signal(id=f"sig-{n}", url=f"https://{domain}/{n}", outlet=domain, domain=domain, date=date(2026, 12, day),
                  headline=headline or f"Headline {n} about {domain}", keyword_class=cls, kind=kind, found_by="gdelt", tier=tier,
                  matched_project_ids=[pid] if pid else [], match_confidence=conf, first_seen=NOW, **kw)


def flagged(*signals):
    return sorted(store.possible_stops(list(signals), TRACKED))


def test_two_independent_outlets_raise_the_flag():
    assert flagged(sig(1, "a.com", headline="Council kills Project Blue"), sig(2, "b.com", headline="Tucson rejects data center plan")) == ["dc-blue"]


@pytest.mark.parametrize("second", [
    None,                                                                         # one outlet
    dict(domain="a.com", headline="Tucson rejects data center plan"),             # the same outlet twice
    dict(domain="b.com", headline="Council kills Project Blue"),                  # one wire story printed twice
    dict(domain="b.com", headline="Tucson rejects data center plan", day=2),      # more than 7 days apart
    dict(domain="b.com", headline="Tucson rejects data center plan", tier=None),  # an outlet nobody reviewed
    dict(domain="b.com", headline="Tucson rejects data center plan", cls="policy"),
    dict(domain="b.com", headline="Tucson rejects data center plan", conf=0.5),   # a weak match
    dict(domain="b.com", headline="Tucson rejects data center plan", status="resolved", resolution="no_change"),
])
def test_anything_less_does_not(second):
    first = sig(1, "a.com", headline="Council kills Project Blue")
    assert flagged(first, *([sig(2, **second)] if second else [])) == []


def test_one_government_page_is_enough_only_when_it_names_the_project():
    assert flagged(sig(1, "pima.gov", kind="government_page", tier=1)) == ["dc-blue"]
    assert flagged(sig(1, "pima.gov", kind="government_page", tier=1, conf=0.6)) == []


def test_only_pipeline_projects_are_flagged():
    assert flagged(sig(1, "x.gov", kind="government_page", tier=1, pid="dc-open")) == []


def test_closing_the_signals_clears_the_flag():
    s = [sig(1, "pima.gov", kind="government_page", tier=1)]
    assert store.resolve(s, ["sig-1", "sig-9"], "no_change", "Minutes concern another case.", NOW) == ["sig-1"]
    assert flagged(*s) == [] and s[0].resolution_note


def test_adding_the_same_news_twice_adds_nothing():
    have = []
    batch = [sig(1, "a.com", headline="Same story"), sig(2, "b.com", headline="Same story"), sig(3, "c.com")]
    assert [s.id for s in store.add(have, batch)] == ["sig-1", "sig-3"]
    assert store.add(have, batch) == []


def test_unreviewed_outlets_stay_off_the_site():
    shown = store.published([sig(1), sig(2, "b.com", tier=None)], date(2026, 12, 15))
    assert [s["id"] for s in shown] == ["sig-1"]


def test_old_leads_are_dropped_but_open_signals_on_projects_are_not():
    old = [sig(1), sig(2, pid=None), sig(3, pid=None, tier=None, domain="b.com")]
    assert [s.id for s in store.prune(old, date(2027, 1, 20))] == ["sig-1", "sig-2"]
    assert [s.id for s in store.prune(old, date(2027, 6, 1))] == ["sig-1"]


def test_digest_text_cannot_mention_people_or_inject_markup():
    from tracker.daily import link, safe
    assert "@someone" not in safe("@someone see #12 <img>") and "\\<img" in safe("<img>")
    assert link("a](http://x) b", "https://e.com/a b>").endswith("(<https://e.com/a%20b%3E>)")


# --- Which state a story is about ---------------------------------------------------------------------------

from collections import Counter  # noqa: E402

from tracker.signals.gdelt import Article, likely_states  # noqa: E402


def story(domain, title, **mentioned):
    c = Counter(mentioned)
    return store.from_article(Article(f"https://{domain}/s", domain, date(2026, 12, 14), title,
                                      likely_states(title, ";".join(f"3#x#US#US{s}" for s in c.elements())), c), "gdelt", Matcher(TRACKED), NOW)


def test_a_local_outlet_is_about_its_own_state_unless_the_story_says_otherwise():
    assert story("kpq.com", "Chelan County weighs six-month data center moratorium", NJ=1).state == "WA"
    assert story("kpq.com", "Virginia county adopts data center moratorium", WA=1).state == "VA"
    assert story("kpq.com", "County adopts data center moratorium", TX=6).state == "TX"
    assert story("newschannel9.com", "Hamilton County to hear data center zoning rules").state is None      # TN or GA: not guessed


def test_stories_of_no_use_are_not_kept():
    assert story("fortune.com", "Data centers and the economy", TX=1, VA=1) is None
    assert story("prnewswire.com", "Data center moratorium in Texas", TX=3) is None
    assert story("kpq.com", "Opinion: ban data centers", WA=3) is None


# --- Feeds and source refreshes -----------------------------------------------------------------------------

from tracker import daily  # noqa: E402
from tracker.ingest import census_c30, epoch, osm_geofabrik  # noqa: E402
from tracker.signals import common, rss  # noqa: E402


def test_rss_and_atom():
    r = rss.items(b"""<?xml version="1.0"?><rss><channel><item><title>Data center &amp;amp; water</title><link>https://e.com/1</link>
        <pubDate>Tue, 15 Dec 2026 09:00:00 -0500</pubDate><media:content url="x"/><description>&lt;p&gt;A data center&lt;/p&gt;</description></item></channel></rss>""")
    assert [(i["url"], i["date"]) for i in r] == [("https://e.com/1", date(2026, 12, 15))] and "A data center" in r[0]["summary"]
    a = rss.items(b"""<feed xmlns="http://www.w3.org/2005/Atom"><entry><title>T</title><link rel="self" href="https://e.com/x"/>
        <link href="https://e.com/2"/><updated>2026-12-14T10:00:00Z</updated></entry></feed>""")
    assert [(i["url"], i["date"]) for i in a] == [("https://e.com/2", date(2026, 12, 14))]


def test_a_bad_epoch_download_never_replaces_a_good_one():
    head = ",".join(sorted(epoch.COLUMNS["data_centers.csv"]))
    good = (head + "\n" + "\n".join(["a" + "," * head.count(",")] * 10)).encode()
    epoch.check_snapshot("data_centers.csv", good, good)
    with pytest.raises(ValueError, match="down from"):
        epoch.check_snapshot("data_centers.csv", "\n".join(good.decode().split("\n")[:6]).encode(), good)
    with pytest.raises(ValueError, match="columns missing"):
        epoch.check_snapshot("data_centers.csv", b"<html>,\n1,2", good)


def test_c30_reads_the_latest_month_and_refuses_a_changed_layout():
    rows = [{"A": "Date", "B": "Total", "C": "Data\ncenter"}, {"A": "Oct-26p", "B": "9", "C": "105186"}, {"A": "Sep-26r", "B": "9", "C": "103000"}]
    assert census_c30.parse(rows) == {"month": "2026-10", "value_musd_saar": 105186.0, "preliminary": True}
    with pytest.raises(ValueError):
        census_c30.parse([{"A": "Date", "B": "Total"}, {"A": "Oct-26p", "B": "9"}])


def test_openstreetmap_states_take_turns():
    now = datetime(2026, 12, 15, tzinfo=timezone.utc)
    seen = {st: {"checked_at": "2026-12-14T00:00:00+00:00"} for st in osm_geofabrik.STATES}
    assert osm_geofabrik.due(seen, now, 8) == []                                  # all refreshed yesterday
    seen["texas"]["checked_at"], seen["ohio"]["checked_at"] = "2026-12-05T00:00:00+00:00", "2026-12-01T00:00:00+00:00"
    del seen["iowa"]
    assert osm_geofabrik.due(seen, now, 8) == ["iowa", "ohio", "texas"]           # never loaded first, then the oldest
    assert osm_geofabrik.due(seen, now, 1) == ["iowa"]


def test_digest_reports_a_first_map_load(monkeypatch):
    monkeypatch.setattr(daily.store, "load", lambda: [])
    monkeypatch.setattr(daily, "read_jsonl", lambda p, *a: [{"id": "dc-1", "name": "New Site", "state": "SC", "status": "under_construction"}])
    rep = {"date": "2026-12-15", "sources": {}, "failures": {}, "notes": [], "changes": [], "flags_raised": [], "flags_cleared": [],
           "bulk": {"SC": {"new": ["dc-1"], "updated": ["dc-2", "dc-3"]}}, "ok": True}
    text = daily.digest(rep)
    assert "1 new records, 2 existing records with added detail. New: New Site" in text
    assert "None in the change log." in text


def test_a_bracketed_code_is_a_name_and_a_running_site_weakens_a_place_match():
    base = {"state": "PA", "aliases": [], "developer": None, "operator": None, "owner": None, "end_user": None}
    m = Matcher([
        {**base, "id": "dc-pax", "name": "Pennsylvania Digital 1 (PAX-1)", "status": "planned", "county": "Cumberland County", "municipality": "Middlesex Township"},
        {**base, "id": "dc-run", "name": "Acme Alpha", "status": "operating", "county": "York County", "municipality": "Delta", "operator": "Acme Compute"},
        {**base, "id": "dc-new", "name": "Acme Beta", "status": "planned", "county": "York County", "municipality": "Delta", "operator": "Acme Compute"}])
    r = m.match("Cumberland County PAX-1 data center advances", {"PA"})
    assert (r.project_ids, r.confidence, r.rule) == (["dc-pax"], 0.95, "name")
    r = m.match("Acme Compute says York County data center is done", {"PA"})
    assert (r.project_ids, r.confidence) == (["dc-new"], 0.50)          # too weak for a badge or a flag


def test_a_data_centers_menu_item_does_not_flag_every_press_release():
    menu = "Key Topics Freedom to Choose Data Centers Newsroom Public Schedule Contact Us "
    listing = menu + "December 15, 2026 Governor Secures $27 Million Investment December 14, 2026 Governor Signs Data Center Order Today"
    clean = lambda doc, title: watch.without_menu(menu + doc, listing, title)  # noqa: E731
    assert not common.DATA_CENTER.search(clean("Governor Secures $27 Million Investment. A paint company will expand.", "Governor Secures $27 Million Investment"))
    assert common.DATA_CENTER.search(clean("Governor Secures Investment. The plant supplies a data center in Erie.", "Governor Secures Investment"))
    assert common.DATA_CENTER.search(clean("Governor Signs Data Center Order Today", "Governor Signs Data Center Order Today"))


@pytest.mark.parametrize("missing,reported", [(3, False), (30, True)])
def test_a_long_gdelt_gap_is_a_failure_not_a_quiet_day(monkeypatch, tmp_path, missing, reported):
    monkeypatch.setattr(daily.gdelt, "scan", lambda *a, **k: ([], set(), {"files_read": 0, "not_posted": missing, "failed": 0, "left": missing, "articles": 0}))
    monkeypatch.setattr(daily.store, "save", lambda *a: None)
    monkeypatch.setattr(daily.watch, "save_state", lambda *a: None)
    monkeypatch.setattr(daily, "OUT", tmp_path)
    monkeypatch.setattr(daily, "update_flags", lambda *a: ([], []))
    from tracker import build
    monkeypatch.setattr(build, "run", lambda **k: {"projects": 0, "held_back": 0, "published_changed": [], "possible_stops": {}, "changes": [], "bulk": {}})
    rep = daily.run(skip={"epoch", "census", "pnnl", "osm", "rss", "watchlist"})
    assert rep["ok"] and ("gdelt gap" in rep["failures"]) == reported


def test_open_headlines_link_to_a_project_added_later():
    def lead(i, headline, state, **k):
        return Signal(**{**dict(id=f"sig-{i}", url=f"https://e{i}.com/a", outlet="E", domain=f"e{i}.com", date=date(2026, 12, 14), headline=headline,
                                keyword_class="stop", kind="news", found_by="gdelt", tier=3, state=state,
                                first_seen=datetime(2026, 12, 14, tzinfo=timezone.utc)), **k})
    signals = [lead(1, "Company halts work at Mason County data center", "WV"), lead(2, "Council denies data center in Ohio", "OH"),
               lead(3, "Mason County data center halted", "WV", status="resolved")]
    new = {"id": "dc-new", "name": "Monarch Cloud Campus", "state": "WV", "status": "under_construction", "county": "Mason County", "owner": "Nscale"}
    assert [s.id for s in store.rematch(signals, Matcher([new]))] == ["sig-1"]
    assert (signals[0].matched_project_ids, signals[0].match_confidence, signals[0].match_rule) == (["dc-new"], 0.60, "county")
    assert not signals[1].matched_project_ids and not signals[2].matched_project_ids
    assert store.rematch(signals, Matcher([new])) == []                  # a second run changes nothing
