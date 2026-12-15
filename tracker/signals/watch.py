"""Change detection on watched government pages (config/watchlist.yaml, `pages`).

Each page's links and its passages about data centers are remembered as hashes
(data/master/watch_state.json). A later run compares them:
  * a new link is opened and searched for data centers and tracked project names; a match raises a signal
    with the document's own link;
  * a changed passage on the page itself raises a signal with the page's link;
  * any other change is only counted in the digest.
The first read of a page is its baseline and raises nothing.
"""

from __future__ import annotations

import hashlib
import json
import re
import time
from dataclasses import dataclass, field
from datetime import date, datetime, timezone
from urllib.parse import unquote, urlparse

from tracker import lookup, net
from tracker.config import MASTER
from tracker.signals.common import DATA_CENTER, classify_passage, clean_headline, norm_url, passages
from tracker.signals.match import Match, Matcher, has_phrase, norm

STATE = MASTER / "watch_state.json"
SKIP_LINK = re.compile(r"^(mailto:|tel:|javascript:)|\.(jpe?g|png|gif|svg|mp4|mp3|ics|zip|css|js)$|/(login|signin|calendar|search|rss|print)\b|"
                       r"facebook\.com|twitter\.com|//x\.com|instagram\.com|youtube\.com|linkedin\.com|addtoany|translate\.google", re.I)
MAX_LINKS = 3000           # older links remembered per page, beyond those now on it
MAX_DOCS_PER_PAGE = 6      # new documents opened per page and run; the rest wait for the next run
MAX_DOC_CHARS = 1_500_000


@dataclass
class Hit:
    url: str
    title: str
    page: dict
    keyword_class: str
    match: Match
    suffix: str = ""


@dataclass
class Result:
    hits: list[Hit] = field(default_factory=list)
    changed: list[str] = field(default_factory=list)          # pages that changed without a data center mention
    errors: dict[str, str] = field(default_factory=dict)
    baseline: list[str] = field(default_factory=list)
    read: int = 0
    docs: int = 0
    unread_docs: int = 0                                      # new links we may not or could not open


def _h(text: str) -> str:
    return hashlib.sha1(text.encode("utf-8")).hexdigest()[:10]


def load_state() -> dict:
    return json.loads(STATE.read_text(encoding="utf-8")) if STATE.exists() else {}


def save_state(state: dict) -> None:
    STATE.write_text(json.dumps(state, indent=0, sort_keys=True), encoding="utf-8", newline="\n")


def usable_links(links: list[list[str]], page_url: str) -> list[tuple[str, str]]:
    """Links worth watching: no menus of social media, files of other kinds or in-page anchors."""
    out, seen = [], set()
    here = norm_url(page_url)
    for text, url in links:
        key = norm_url(url.split("#")[0])
        if key == here or key in seen or SKIP_LINK.search(url):
            continue
        seen.add(key)
        out.append((text, url.split("#")[0]))
    return out


def doc_title(link_text: str, url: str, page: dict) -> str:
    """A title for a document: its link text, or the page's title and the file name when the link only
    says "Agenda", "Full Story" or "PDF"."""
    t = clean_headline(link_text)
    if len(t.split()) >= 3:
        return t
    slug = " ".join(re.sub(r"\.(pdf|html?|aspx|docx?)$", "", unquote(urlparse(url).path).rstrip("/").rsplit("/", 1)[-1]).replace("-", " ").replace("_", " ").split())
    return clean_headline(" ".join(x for x in (slug if len(slug.split()) >= 4 else page["title"], f"({t})" if t and len(slug.split()) < 4 else "") if x))


def without_menu(doc: str, listing: str, title: str) -> str:
    """The document without data center mentions that belong to the site's menu or footer: the same words
    around the mention also appear on the page that lists the document. A "Data Centers" menu item would
    otherwise flag every press release on the site. A headline about data centers is kept as it is."""
    if DATA_CENTER.search(title):
        return doc
    page = f" {norm(listing)} "
    out, last = [], 0
    for m in DATA_CENTER.finditer(doc):
        before = norm(doc[max(0, m.start() - 80):m.start()]).split()[-3:]
        after = norm(doc[m.end():m.end() + 80]).split()[:3]
        if len(before) + len(after) >= 3 and f" {' '.join([*before, *norm(m.group()).split(), *after])} " in page:
            out.append(doc[last:m.start()])
            last = m.end()
    return "".join(out) + doc[last:]


def class_of(texts: list[str]) -> str:
    """The strongest class among a document's passages."""
    got = {classify_passage(t) for t in texts}
    return next((k for k in ("stop", "policy", "approval", "construction") if k in got), "other")


def inspect(text: str, page: dict, matcher: Matcher) -> tuple[list[str], Match]:
    """The passages that matter in a document, and the project they concern.
    A named project's own passages decide the class, so another case's denial in the same minutes does not count."""
    state = page["state"]
    hay_all = norm(text)
    named = [n for n, pid in matcher.names.items() if matcher.by_id[pid]["state"] == state and f" {n} " in f" {hay_all} "]
    for n in sorted(named, key=len, reverse=True):
        pat = re.compile(r"[\W_]+".join(re.escape(w) for w in n.split()), re.I)
        near = passages(text, pat)
        # A code name such as "Project Atlas" counts only in a document that also discusses data centers.
        if near and (DATA_CENTER.search(text) or DATA_CENTER.search(n)):
            pid = matcher.names[n]
            return near, Match([pid], 0.95, "name", state, page["jurisdiction"])
    near = passages(text, DATA_CENTER)
    if not near:
        return [], Match([])
    nothing = Match([], None, None, state, page["jurisdiction"])
    if not page.get("kind", "").startswith("local"):
        return near, nothing
    # A local page: the tracked projects in that town or county, narrowed by a company named in a passage.
    here = matcher.at(state, page.get("municipality"), page.get("county"))
    named_here = {pid: [t for t in near if any(has_phrase(norm(t), o) for o in matcher.companies[pid])] for pid in here}
    named_here = {pid: ts for pid, ts in named_here.items() if ts}
    if len(named_here) == 1:
        (pid, ts), = named_here.items()
        return ts, Match([pid], 0.85, "company+place", state, page["jurisdiction"])
    if len(here) == 1:
        return near, Match(list(here), 0.60, "only tracked project here", state, page["jurisdiction"])
    return near, nothing


def run(pages: list[dict], client, matcher: Matcher, state: dict, today: date | None = None,
        budget_s: float = 2400, max_age_s: int = 6 * 3600) -> Result:
    """Check every page. `state` is updated in place. One failing page never blocks the others."""
    today = today or datetime.now(timezone.utc).date()
    res, start = Result(), time.monotonic()
    for page in pages:
        if time.monotonic() - start > budget_s:
            res.errors[page["id"]] = "not reached: time budget used"
            continue
        prev = state.get(page["id"])
        ok, head, text = lookup.fetch(page["url"], max_age_s=max_age_s, findings=False)
        if not ok:
            res.errors[page["id"]] = head.split("\n")[-1][:160]
            if prev is not None:
                prev["errors"] = prev.get("errors", 0) + 1
            continue
        res.read += 1
        links = usable_links(lookup.cached_links(page["url"]), page["url"])
        about = [_h(norm(re.sub(r"\d+", "", t))) for t in passages(text, DATA_CENTER)]      # digits out: counters and clocks
        if not links and not text.strip():
            res.errors[page["id"]] = "empty page"
            continue
        if prev is None or prev.get("url") != page["url"]:
            state[page["id"]] = {"url": page["url"], "links": sorted({_h(norm_url(u)) for _, u in links}),
                                 "about": sorted(set(about)), "since": today.isoformat()}
            res.baseline.append(page["id"])
            continue
        known = set(prev["links"])
        new = [(t, u) for t, u in links if _h(norm_url(u)) not in known]
        raised, opened, later = False, 0, set()
        # A redesigned page shows every link as new: take it as a fresh baseline.
        if len(new) > 60 and len(new) > 0.8 * len(links):
            new = []
        for text_, url in new:
            if opened >= MAX_DOCS_PER_PAGE or time.monotonic() - start > budget_s:
                later.add(_h(norm_url(url)))
                continue
            title = doc_title(text_, url, page)
            dok, _, doc = lookup.fetch(url, max_age_s=max_age_s, findings=False)
            opened += 1
            if not dok or len(doc.strip()) < 50:          # refused, failed, or a scan with no text
                res.unread_docs += 1
                doc = title                               # the link text alone may still name a project
            else:
                res.docs += 1
                doc = without_menu(doc, text, text_)
            near, m = inspect(doc[:MAX_DOC_CHARS], page, matcher)
            if near:
                res.hits.append(Hit(url, f"{page['publisher']}: {title}", page, class_of(near), m))
                raised = True
        fresh = set(about) - set(prev.get("about", []))
        if fresh and not raised:
            near = [t for t in passages(text, DATA_CENTER) if _h(norm(re.sub(r"\d+", "", t))) in fresh]
            _, m = inspect(" ".join(near), page, matcher)
            res.hits.append(Hit(page["url"], f"{page['publisher']}: {page['title']} (page changed)", page, class_of(near), m,
                                suffix=f"#{today.isoformat()}"))
            raised = True
        if new and not raised:
            res.changed.append(page["id"])
        if new or fresh or set(about) != set(prev.get("about", [])):
            now_links = {_h(norm_url(u)) for _, u in links} - later
            # Links that scrolled off the page stay known for a while, so they are not "new" if they return.
            gone = [h for h in prev["links"] if h not in now_links][:MAX_LINKS]
            state[page["id"]] = {"url": page["url"], "links": sorted(now_links | set(gone)), "about": sorted(set(about)),
                                 "since": prev.get("since"), "changed": today.isoformat()}
        else:
            prev.pop("errors", None)
    return res
