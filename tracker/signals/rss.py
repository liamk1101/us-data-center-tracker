"""Publisher RSS and Atom feeds (config/watchlist.yaml, `feeds`). Only outlets whose terms allow automated
access are listed. The headline, link and date are kept; the summary is read only to see whether the story
concerns a data center, and is not stored."""

from __future__ import annotations

from datetime import date, datetime, timedelta, timezone
from email.utils import parsedate_to_datetime

from bs4 import BeautifulSoup
from lxml import etree

from tracker import net
from tracker.signals.common import DATA_CENTER, clean_headline
from tracker.signals.gdelt import Article, likely_states
from tracker.verify import gate


def _date(text: str | None) -> date | None:
    if not text:
        return None
    try:
        return parsedate_to_datetime(text).date()
    except (TypeError, ValueError):
        try:
            return datetime.fromisoformat(text.strip().replace("Z", "+00:00")).date()
        except ValueError:
            return None


def items(content: bytes) -> list[dict]:
    """[{title, url, date, summary}] from RSS 2.0, RSS 1.0 or Atom."""
    root = etree.fromstring(content, etree.XMLParser(recover=True, resolve_entities=False, no_network=True, huge_tree=False))
    if root is None:
        return []
    out = []
    for it in root.iter("{*}item", "{*}entry"):
        d = {"title": "", "url": "", "date": None, "summary": ""}
        for ch in it:
            if not isinstance(ch.tag, str):
                continue
            tag, text = ch.tag.rsplit("}", 1)[-1].lower(), "".join(ch.itertext()).strip()
            if tag == "title" and not d["title"]:
                d["title"] = BeautifulSoup(text, "lxml").get_text(" ")
            elif tag == "link" and not d["url"] and ch.get("rel", "alternate") == "alternate":
                d["url"] = ch.get("href") or text
            elif tag in ("pubdate", "date", "published", "updated") and d["date"] is None:
                d["date"] = _date(text)
            elif tag in ("description", "summary", "encoded", "content"):
                d["summary"] += " " + BeautifulSoup(text, "lxml").get_text(" ")[:4000]
        if d["title"] and d["url"].startswith("http"):
            out.append(d)
    return out


def read(feed: dict, client) -> list[dict]:
    if gate.classify(feed["url"])[2] != "allowed":
        raise PermissionError("automated access not allowed in config/sources_allowlist.yaml")
    r = net.get(feed["url"], client)
    r.raise_for_status()
    got = items(r.content)
    if not got:
        raise ValueError("no items in the feed")
    return got


def scan(feeds: list[dict], client, today: date | None = None, days: int = 3) -> tuple[list[Article], dict[str, str]]:
    """-> (articles about data centers from the last `days`, {feed id: error})."""
    today = today or datetime.now(timezone.utc).date()
    arts, errors = [], {}
    for feed in feeds:
        try:
            for it in read(feed, client):
                day = it["date"] or today
                if day < today - timedelta(days=days) or not DATA_CENTER.search(it["title"] + " " + it["summary"]):
                    continue
                title = clean_headline(it["title"])
                states = likely_states(title, "") or set(feed.get("states") or [])
                arts.append(Article(it["url"], feed.get("domain") or gate.host_of(it["url"]), min(day, today), title, states))
        except Exception as ex:  # noqa: BLE001 - one failing feed never blocks the others
            errors[feed["id"]] = f"{type(ex).__name__}: {ex}"[:160]
    return arts, errors
