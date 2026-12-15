"""The signal store (data/master/signals.jsonl), the "Possible stop: unverified" flag, and what the site shows."""

from __future__ import annotations

import re
from datetime import date, datetime, timedelta, timezone

from rapidfuzz import fuzz

from tracker.config import MASTER
from tracker.signals.common import Signal, classify_headline, named_states, norm_url, signal_id
from tracker.signals.gdelt import Article
from tracker.signals.match import PIPELINE, Matcher, norm
from tracker.signals.outlets import outlet_of
from tracker.store import read_jsonl, write_jsonl

SIGNALS = MASTER / "signals.jsonl"
FLAG_WINDOW = timedelta(days=7)
FLAG_CONFIDENCE = 0.60
PAGE_CONFIDENCE = 0.85              # one government page is enough only when it names the project
KEEP_DAYS = 90                      # closed or unmatched signals leave the file after this long
KEEP_UNREVIEWED_DAYS = 30           # so do headlines from outlets nobody has reviewed
SHOW_DAYS = 60
OPINION = re.compile(r"/(?:opinions?|letters?(?:-to-the-editor)?|editorials?|columns?|columnists?|commentary|op-?eds?|guest)\b", re.I)
OPINION_HEAD = re.compile(r"^(?i:letters?\b|column\b|opinion\b|editorial\b|guest (?:column|view)|op-?ed\b|commentary\b|national view\b|your view)|"
                          r"^[A-Z][A-Z.' ]{3,30}:|(?i:\bmy view\b|: why i\b)")


def load() -> list[Signal]:
    return read_jsonl(SIGNALS, Signal)


def save(signals: list[Signal]) -> None:
    write_jsonl(SIGNALS, signals, key=lambda s: (s.date.isoformat(), s.id))


def from_article(a: Article, found_by: str, matcher: Matcher, now: datetime) -> Signal | None:
    """A signal for an article, or None when it is of no use here: an excluded or banned site, or a story
    with no tracked project, no reviewed outlet and nothing that happened."""
    o = outlet_of(a.url, a.domain)
    if o is None:
        return None
    states = set(a.states)
    if o.states and len(named_states(a.title)) != 1:
        # A local outlet covers its own area unless the headline names another state, or the article
        # mentions another one repeatedly and its own never.
        elsewhere = a.mentioned and not (o.states & set(a.mentioned)) and max(a.mentioned.values()) >= 4
        if not elsewhere:
            states = set(o.states & set(a.mentioned)) or set(o.states)
    cls = "other" if OPINION.search(a.url) or OPINION_HEAD.search(a.title) else classify_headline(a.title)
    m = matcher.match(a.title, states, about_data_center=True)
    if not m.project_ids and (cls == "other" and not (m.place and o.tier) or len(states) != 1 and not o.states):
        return None
    return Signal(id=signal_id(a.url), url=a.url, outlet=o.name, domain=o.domain, date=a.date, headline=a.title,
                  keyword_class=cls, kind="government_page" if o.tier == 1 and o.domain.endswith((".gov", ".us")) else "news", found_by=found_by, tier=o.tier,
                  state=m.state or (next(iter(states)) if len(states) == 1 else None), place=m.place,
                  matched_project_ids=m.project_ids, match_confidence=m.confidence, match_rule=m.rule, first_seen=now)


def from_hit(h, now: datetime) -> Signal:
    return Signal(id=signal_id(h.url, h.suffix), url=h.url, outlet=h.page["publisher"], domain=norm_url(h.url).split("/")[2],
                  date=now.date(), headline=h.title[:200], keyword_class=h.keyword_class, kind="government_page",
                  found_by="watchlist", tier=1, state=h.page["state"] if len(h.page["state"]) == 2 and h.page["state"] != "US" else None,
                  place=h.match.place, matched_project_ids=h.match.project_ids, match_confidence=h.match.confidence,
                  match_rule=h.match.rule, first_seen=now)


def add(existing: list[Signal], new: list[Signal]) -> list[Signal]:
    """Append signals not seen before. -> the ones added. The same headline at several outlets is one
    syndicated story: the first copy is kept, from a reviewed outlet when there is one."""
    have = {s.id for s in existing}
    titles = {norm(s.headline) for s in existing if s.kind == "news"}
    added = []
    for s in sorted(new, key=lambda s: (s.tier is None, not s.matched_project_ids, s.date, s.id)):
        key = norm(s.headline)
        if s.id in have or (s.kind == "news" and key in titles):
            continue
        have.add(s.id)
        if s.kind == "news":
            titles.add(key)
        added.append(s)
    existing.extend(added)
    return added


def rematch(signals: list[Signal], matcher: Matcher) -> list[Signal]:
    """Link open headlines that matched nothing to projects added since. -> the ones linked."""
    out = []
    for s in signals:
        if s.kind != "news" or s.status != "open" or s.matched_project_ids:
            continue
        m = matcher.match(s.headline, {s.state} if s.state else set(), about_data_center=True)
        if m.project_ids:
            s.matched_project_ids, s.match_confidence, s.match_rule = m.project_ids, m.confidence, m.rule
            s.state, s.place = s.state or m.state, m.place or s.place
            out.append(s)
    return out


def prune(signals: list[Signal], today: date) -> list[Signal]:
    """Old leads leave the file (they stay in git history). Open signals on a tracked project never do."""
    out = []
    for s in signals:
        age = (today - s.date).days
        if s.status == "open" and s.matched_project_ids:
            out.append(s)
        elif age <= (KEEP_UNREVIEWED_DAYS if s.tier is None else KEEP_DAYS):
            out.append(s)
    return out


def _independent(a: Signal, b: Signal) -> bool:
    """Different outlets, and not one wire story printed twice."""
    return a.domain != b.domain and fuzz.token_set_ratio(norm(a.headline), norm(b.headline)) < 90


def possible_stops(signals: list[Signal], projects: list[dict]) -> dict[str, list[Signal]]:
    """Brief 6.1 step 4: two independent reviewed outlets within 7 days, or one Tier 1 government page, with a
    "stop" signal for the same pipeline project. Closing the signals clears the flag."""
    live = {p["id"] for p in projects if p["status"] in PIPELINE}
    by: dict[str, list[Signal]] = {}
    for s in signals:
        if s.status == "open" and s.keyword_class == "stop" and s.tier in (1, 3) and (s.match_confidence or 0) >= FLAG_CONFIDENCE:
            for pid in s.matched_project_ids:
                if pid in live:
                    by.setdefault(pid, []).append(s)
    out = {}
    for pid, ss in by.items():
        official = [s for s in ss if s.kind == "government_page" and s.match_confidence >= PAGE_CONFIDENCE]
        pairs = [x for i, a in enumerate(ss) for b in ss[i + 1:] if abs(a.date - b.date) <= FLAG_WINDOW and _independent(a, b) for x in (a, b)]
        because = {s.id: s for s in official + pairs}
        if because:
            out[pid] = sorted(because.values(), key=lambda s: (s.date, s.id))
    return out


def resolve(signals: list[Signal], ids: list[str], outcome: str, note: str, now: datetime | None = None) -> list[str]:
    """Close signals after a research run has read the documents. -> ids closed."""
    now = now or datetime.now(timezone.utc).replace(microsecond=0)
    done = []
    for s in signals:
        if s.id in ids and s.status == "open":
            s.status, s.resolution, s.resolution_note, s.resolved_at = "resolved", outcome, note, now
            done.append(s.id)
    return done


def published(signals: list[Signal], today: date) -> list[dict]:
    """What the site lists: reviewed outlets and government pages only, from the last 60 days, plus anything
    still open on a tracked project. Headlines from outlets nobody has reviewed stay off the site."""
    out = []
    for s in signals:
        if s.tier is None or s.resolution in ("not_relevant", "duplicate"):
            continue
        if (today - s.date).days > SHOW_DAYS and not (s.status == "open" and s.matched_project_ids):
            continue
        d = s.model_dump(mode="json", exclude_none=True,
                         include={"id", "url", "outlet", "date", "headline", "keyword_class", "kind", "state", "place",
                                  "matched_project_ids", "match_confidence", "status"})
        out.append(d)
    return sorted(out, key=lambda d: (d["date"], d["id"]), reverse=True)
