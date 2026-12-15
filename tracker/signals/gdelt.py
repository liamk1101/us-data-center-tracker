"""News discovery from the GDELT Project's raw 15-minute article files (Global Knowledge Graph 2.1).

The files are static downloads with no key and no request limit, and they list every article GDELT
monitored: its link, outlet, headline and the places it mentions. The DOC 2.0 search API was tried first
and dropped: it refused most requests ("limit requests to one every 5 seconds", even at 15-second
spacing) and returned only a sample. Same terms: any use, with credit to the GDELT Project.

Only the link, outlet, date and headline are kept. Articles are never opened here.
"""

from __future__ import annotations

import html
import io
import re
import time
import zipfile
from collections import Counter
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta, timezone

import httpx

from tracker import net
from tracker.signals.common import DATA_CENTER, clean_headline, named_states

BASE = "https://data.gdeltproject.org/gdeltv2"
STEP = timedelta(minutes=15)
URL_HIT = re.compile(r"data[-_]?cent(?:er|re)s?\b|hyperscale", re.I)


@dataclass
class Article:
    url: str
    domain: str
    date: date
    title: str
    states: set[str] = field(default_factory=set)      # states the article is probably about
    mentioned: Counter = field(default_factory=Counter)   # how often it mentions each state


def slots(now: datetime, hours: int) -> list[str]:
    """Timestamps of the files covering the last `hours`, newest first."""
    t = now.astimezone(timezone.utc).replace(second=0, microsecond=0)
    t -= timedelta(minutes=t.minute % 15)
    return [(t - STEP * k).strftime("%Y%m%d%H%M%S") for k in range(hours * 4)]


def mentions(locations: str) -> Counter:
    """How often each state is mentioned (GDELT's V2Locations: one entry per mention)."""
    seen = Counter()
    for loc in locations.split(";"):
        p = loc.split("#")
        if len(p) > 3 and p[2] == "US" and re.fullmatch(r"US[A-Z]{2}", p[3]):
            seen[p[3][2:]] += 1
    return seen


def likely_states(title: str, locations: str) -> set[str]:
    """A state named in the headline wins. Otherwise the state mentioned most in the article, if it is
    mentioned at least twice as often as the next; failing that, every state mentioned."""
    named = named_states(title)
    if len(named) == 1:
        return named
    seen = mentions(locations)
    if not seen:
        return named
    top = seen.most_common(2)
    if len(top) == 1 or top[0][1] >= 2 * top[1][1]:
        return {top[0][0]}
    return set(seen)


def parse(content: bytes) -> list[Article]:
    z = zipfile.ZipFile(io.BytesIO(content))
    out = []
    for line in z.read(z.namelist()[0]).decode("utf-8", "replace").split("\n"):
        f = line.split("\t")
        if len(f) < 27 or not f[4].startswith("http"):
            continue
        m = re.search(r"<PAGE_TITLE>(.*?)</PAGE_TITLE>", f[26], re.S)
        title = clean_headline(html.unescape(m.group(1))) if m else ""
        if not title or not (DATA_CENTER.search(title) or URL_HIT.search(f[4])):
            continue
        seen = datetime.strptime(f[1][:8], "%Y%m%d").date()
        pub = re.search(r"<PAGE_PRECISEPUBTIMESTAMP>(\d{8})", f[26])
        day = min(datetime.strptime(pub.group(1), "%Y%m%d").date(), seen) if pub else seen
        out.append(Article(f[4].strip(), f[3].strip().lower(), day, title, likely_states(title, f[10]), mentions(f[10])))
    return out


def scan(client: httpx.Client, done: set[str], now: datetime | None = None, hours: int = 48,
         budget_s: float = 1500) -> tuple[list[Article], set[str], dict]:
    """Read the files of the last `hours` not yet in `done`. -> (articles, files read, counts).
    A file GDELT has not posted yet is tried again on the next run."""
    now = now or datetime.now(timezone.utc)
    arts, read, missing, failed, start = [], set(), 0, 0, time.monotonic()
    for ts in slots(now, hours):
        if ts in done:
            continue
        if time.monotonic() - start > budget_s or failed >= 10:
            break
        try:
            r = net.get(f"{BASE}/{ts}.gkg.csv.zip", client)
            if r.status_code == 404:
                missing += 1
                continue
            r.raise_for_status()
            arts += parse(r.content)
            read.add(ts)
        except (httpx.HTTPError, zipfile.BadZipFile, ValueError):
            failed += 1
    left = len([t for t in slots(now, hours) if t not in done and t not in read])
    return arts, read, {"files_read": len(read), "not_posted": missing, "failed": failed, "left": left, "articles": len(arts)}
