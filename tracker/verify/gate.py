"""Verification gate for proposed changes (brief section 6.2, step 3). Deterministic code, no model calls.

For each proposed change:
 (a) the source domain must be on the allowlist and not excluded or banned; the gate decides the tier;
 (b) if the domain allows automated access, re-fetch the page and confirm the excerpt is on it.
     Domains whose terms bar automated access (or are unchecked) are never fetched: the change goes to
     review/pending_human.json unless another fetched source in the same batch corroborates it;
 (c) every number and date in the new value must appear in the excerpt; excerpts are under 30 words;
 (d) corroboration: status "stopped", new cost figures and state-policy changes need a Tier 1 source or
     two independent Tier 2/3 sources; other fields need one Tier 1-3 source.
Passing changes are returned as accepted; failing ones are rejected with a reason. A new record is
created only if its required fields all pass; otherwise none of its changes apply (nothing half-applied).
"""

from __future__ import annotations

import io
import re
from dataclasses import dataclass, field
from datetime import date, datetime, timezone
from urllib.parse import urlparse

from bs4 import BeautifulSoup
from rapidfuzz import fuzz

from tracker import net
from tracker.config import allowlist
from tracker.verify import textmatch as tm

MAX_EXCERPT_WORDS = 29
STRICT_FIELDS = {"cost_disclosed_usd", "state_policy"}
MONEY_FIELDS = {"cost_disclosed_usd", "cost_estimate_usd"}
DATE_FIELDS = {"announced_date", "application_date", "approval_date", "construction_start_date",
               "construction_end_date", "decision_date", "cost_announced_date", "status_as_of"}
NUMBER_FIELDS = {"cost_disclosed_usd", "mw_it", "mw_facility", "sq_ft", "acres", "buildings"}
NAME_FIELDS = {"name", "developer", "operator", "owner", "end_user", "aliases", "opposition_groups",
               "municipality", "county"}
REQUIRED_NEW = {"name", "status", "state"}


@dataclass
class Change:
    id: str
    target: str                 # existing project id, or "new:<key>"
    field: str
    value: object
    url: str
    publisher: str
    title: str
    pub_date: date | None
    excerpt: str
    notes: str = ""


@dataclass
class Verdict:
    change: Change
    ok: bool
    tier: int | None = None
    domain: str | None = None
    reason: str | None = None
    pending_human: bool = False
    notes: list[str] = field(default_factory=list)


def host_of(url: str) -> str:
    return (urlparse(url).hostname or "").lower().removeprefix("www.")


def registrable(host: str) -> str:
    parts = host.split(".")
    return ".".join(parts[-3:]) if len(parts) > 2 and parts[-2] in ("co", "com", "gov", "org", "state") else ".".join(parts[-2:])


def _match(host: str, domain: str) -> bool:
    return host == domain or host.endswith("." + domain)


def classify(url: str) -> tuple[str, int | None, str]:
    """-> (category, tier, automated_access). category: tier | excluded | banned | lead_only | discovery | unlisted"""
    host = host_of(url)
    a = allowlist()
    for d in a["excluded"]["domains"]:
        if _match(host, d["domain"]):
            return "excluded", None, "barred"
    for d in a["banned"]["domains"]:
        if _match(host, d if isinstance(d, str) else d["domain"]):
            return "banned", None, "barred"
    for d in a["discovery_only"]["domains"]:
        if _match(host, d["domain"]):
            return "discovery", None, d.get("automated_access", "unknown")
    for d in a["lead_only"]["domains"]:
        if _match(host, d["domain"]):
            return "lead_only", None, "barred"
    for tier_key, tier in (("tier1", 1), ("tier2", 2), ("tier3", 3)):
        t = a[tier_key]
        for d in t.get("domains", []) + t.get("extra_domains", []) + t.get("company_domains", []):
            if _match(host, d["domain"]):
                return "tier", tier, d.get("automated_access", "unknown")
        for suf in t.get("domain_suffixes", []):
            if host.endswith(suf):
                return "tier", tier, "allowed"
    return "unlisted", None, "unknown"


def page_text(url: str, client) -> str:
    r = net.get(url, client)
    r.raise_for_status()
    ctype = r.headers.get("content-type", "")
    if "pdf" in ctype or url.lower().endswith(".pdf"):
        import pymupdf
        doc = pymupdf.open(stream=io.BytesIO(r.content), filetype="pdf")
        return " ".join(p.get_text() for p in doc)
    soup = BeautifulSoup(r.text, "lxml")
    for t in soup(["script", "style", "noscript"]):
        t.decompose()
    return soup.get_text(" ")


def check_value(ch: Change) -> tuple[bool, str | None, list[str]]:
    notes = []
    v, e = ch.value, ch.excerpt
    if ch.field in DATE_FIELDS:
        try:
            d = v if isinstance(v, date) else date.fromisoformat(str(v))
        except ValueError:
            return False, f"not a date: {v!r}", notes
        ok, note = tm.date_in(d, e, ch.pub_date)
        if note:
            notes.append(note)
        return ok, None if ok else f"date {d} not found in excerpt", notes
    if ch.field in NUMBER_FIELDS:
        try:
            x = float(v)
        except (TypeError, ValueError):
            return False, f"not a number: {v!r}", notes
        ok = tm.number_in(x, e, money=ch.field in MONEY_FIELDS, megawatts=ch.field in ("mw_it", "mw_facility"))
        return ok, None if ok else f"number {v} not found in excerpt", notes
    if isinstance(v, str):
        if not tm.digits_in_text(v, e):
            return False, "a number in the value is not in the excerpt", notes
        if ch.field in NAME_FIELDS and fuzz.partial_ratio(tm.norm(v), tm.norm(e)) < 85:
            return False, f"value {v!r} not found in excerpt", notes
    return True, None, notes


def verify(changes: list[Change], fetch: bool = True, client=None) -> list[Verdict]:
    verdicts: list[Verdict] = []
    cache: dict[str, str | Exception] = {}
    own = client is None and fetch
    client = client or (net.client() if fetch else None)
    try:
        for ch in changes:
            vd = Verdict(change=ch, ok=False, domain=host_of(ch.url))
            cat, tier, access = classify(ch.url)
            vd.tier = tier
            if cat in ("excluded", "banned", "lead_only", "discovery"):
                vd.reason = f"source domain is {cat.replace('_', '-')}"
            elif cat == "unlisted":
                vd.reason = "source domain is not on the allowlist (check its terms, then add it)"
            elif not ch.excerpt or tm.word_count(ch.excerpt) > MAX_EXCERPT_WORDS:
                vd.reason = "excerpt missing or 30 words or longer"
            else:
                ok, why, notes = check_value(ch)
                vd.notes += notes
                if not ok:
                    vd.reason = why
                elif access != "allowed":
                    vd.pending_human = True
                    vd.reason = f"automated access {access} for {vd.domain}: needs human confirmation"
                elif not fetch:
                    vd.reason = "fetch disabled"
                else:
                    if ch.url not in cache:
                        try:
                            cache[ch.url] = page_text(ch.url, client)
                        except Exception as ex:   # noqa: BLE001
                            cache[ch.url] = ex
                    text = cache[ch.url]
                    if isinstance(text, PermissionError):
                        # robots.txt says no: never fetch; a person confirms it instead.
                        vd.pending_human = True
                        vd.reason = f"robots.txt disallows fetching {vd.domain}: needs human confirmation"
                    elif isinstance(text, Exception):
                        vd.reason = f"could not fetch source: {text!r}"[:300]
                    elif not tm.excerpt_on_page(ch.excerpt, text):
                        vd.reason = "excerpt not found on the source page"
                    else:
                        vd.ok = True
            verdicts.append(vd)
    finally:
        if own:
            client.close()
    return apply_corroboration(verdicts)


def _needs_strict(ch: Change) -> bool:
    return ch.field in STRICT_FIELDS or (ch.field == "status" and str(ch.value) == "stopped")


def _same_value(a: object, b: object) -> bool:
    try:
        return abs(float(a) - float(b)) < 1e-6 * max(1.0, abs(float(a)))
    except (TypeError, ValueError):
        return tm.norm(str(a)) == tm.norm(str(b))


def apply_corroboration(verdicts: list[Verdict]) -> list[Verdict]:
    """Strict fields need Tier 1, or two independent passing Tier 2/3 sources with the same value.
    A human-pending change is released if a passing, fetched source corroborates the same value."""
    for vd in verdicts:
        ch = vd.change
        peers = [o for o in verdicts if o is not vd and o.ok and o.change.target == ch.target
                 and o.change.field == ch.field and _same_value(o.change.value, ch.value)]
        if vd.pending_human and peers:
            vd.pending_human = False
            vd.ok = False
            vd.reason = "not fetched (automated access not allowed); fact carried by a corroborating source"
        if vd.ok and _needs_strict(ch) and vd.tier != 1:
            independent = {registrable(o.domain or "") for o in peers if o.tier in (2, 3)} - {registrable(vd.domain or "")}
            tier1 = any(o.tier == 1 for o in peers)
            if not independent and not tier1:
                vd.ok = False
                vd.pending_human = True     # a person can confirm it against a Tier 1 record
                vd.reason = "needs a Tier 1 source or two independent Tier 2/3 sources: queued for a person"
    return verdicts


def now() -> datetime:
    return datetime.now(timezone.utc).replace(microsecond=0)
