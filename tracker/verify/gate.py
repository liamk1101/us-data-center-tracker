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

# Fields a proposal may set. Coordinates come only from geocoding a stated address or place; risk,
# signals and third-party cost estimates are not research facts.
PROPOSABLE = {
    "name", "aliases", "developer", "operator", "owner", "end_user",
    "address", "municipality", "county", "state",
    "status", "status_detail", "stage", "status_as_of",
    "cost_disclosed_usd", "cost_basis", "cost_announced_date", "mw_it", "mw_facility", "mw_basis",
    "sq_ft", "acres", "buildings",
    "announced_date", "application_date", "approval_date", "construction_start_date", "construction_end_date",
    "decision_date", "zoning_path", "permits", "utility", "iso_rto", "interconnection_status",
    "energization_status", "site_control", "opposition_groups", "litigation", "officials_opposed",
}
NAME_FIELDS = NAME_FIELDS | {"utility", "iso_rto"}
# Dates that may lie in the future when they are stated as expected.
EXPECTABLE = {"announced_date", "application_date", "approval_date", "construction_start_date", "construction_end_date"}
FORWARD_CUE = re.compile(
    r"expect|anticipat|plan|schedul|slated|target|projected|estimat|aim|goal|\bwill\b|\bwould\b|\bcould\b"
    r"|\bby\b|set to|on track|to be (complete|finish|operational|online|built|done)|hope|intend|propos|is to\b|are to\b"
    r"|\bphase\b|timeline|forecast|due\b|\bexpects?\b|\bslate\b")
ENUMS = {
    "status": {
        "operating": r"operat|\bopen(ed|s|ing)?\b|online|on-line|\blive\b|in service|energiz|running|serv(es|ing)"
                     r"|existing|launched|completed|houses|hosting",
        "under_construction": r"construct|\bbuild(ing|s)?\b|broke ground|groundbreak|break(s)? ground|underway|under way"
                              r"|erect|site work|grading|being built|vertical|began work|work (has )?beg|started work|crews|rising",
        "planned": r"plan|propos|announc|approv|rezon|applica|appl(y|ied|ies)|\bwould\b|\bwill\b|intend|seek|request"
                   r"|permit|consider|future|develop|pursu|\bnew\b",
        "stopped": r"deni|deny|withdr|cancel|reject|terminat|paus|halt|scrap|abandon|pull(ed|s|ing)? out|back(ed|s)? out"
                   r"|walk(ed|s)? away|dropped|shelv|end(ed|s)? (its )?plans|no longer|vot(ed|e|es) (down|against|no)|killed|block",
    },
    "stage": {
        "announced": r"announc|unveil|plan|propos|reveal",
        "application_filed": r"appl(y|ied|ication)|filed|submit|request|petition|sought|seek",
        "approved": r"approv|grant|passed|\bvot|authoriz|okay|green.?light|sign(ed)? off",
        "permits_issued": r"permit|issu|licens",
        "site_work": r"site work|grading|clear|excavat|broke ground|groundbreak|ground|dirt|earthwork|site prep|construct",
        "vertical": r"vertical|steel|construct|structure|erect|rising|rise|walls|roof|building",
        "energized": r"energiz|power(ed)? (on|up)|online|operat|in service|substation|live\b",
    },
    "zoning_path": {
        "by_right": r"by.right|permitted use|allowed use|zoned for|already zoned|no rezoning|does not require|without (a )?rezoning",
        "rezoning": r"rezon|zoning change|zoning map amendment|zone change|change (the|its) zoning|zoning reclassification|reclassif",
        "conditional_use": r"conditional use|special use|special exception|special permit|conditional|\bcup\b|\bsup\b|use permit",
        "annexation": r"annex",
    },
    "site_control": {
        "owned": r"purchas|bought|acquir|\bowns?\b|owned|closed on|\bsale\b|\bsold\b|deed",
        "under_contract": r"contract|option|agreement to (buy|purchase)|under agreement|pending sale",
    },
}
US_STATES = {
    "AL": "Alabama", "AK": "Alaska", "AZ": "Arizona", "AR": "Arkansas", "CA": "California", "CO": "Colorado",
    "CT": "Connecticut", "DE": "Delaware", "DC": "District of Columbia", "FL": "Florida", "GA": "Georgia",
    "HI": "Hawaii", "ID": "Idaho", "IL": "Illinois", "IN": "Indiana", "IA": "Iowa", "KS": "Kansas",
    "KY": "Kentucky", "LA": "Louisiana", "ME": "Maine", "MD": "Maryland", "MA": "Massachusetts",
    "MI": "Michigan", "MN": "Minnesota", "MS": "Mississippi", "MO": "Missouri", "MT": "Montana",
    "NE": "Nebraska", "NV": "Nevada", "NH": "New Hampshire", "NJ": "New Jersey", "NM": "New Mexico",
    "NY": "New York", "NC": "North Carolina", "ND": "North Dakota", "OH": "Ohio", "OK": "Oklahoma",
    "OR": "Oregon", "PA": "Pennsylvania", "RI": "Rhode Island", "SC": "South Carolina", "SD": "South Dakota",
    "TN": "Tennessee", "TX": "Texas", "UT": "Utah", "VT": "Vermont", "VA": "Virginia", "WA": "Washington",
    "WV": "West Virginia", "WI": "Wisconsin", "WY": "Wyoming",
}


def parse_date_value(v) -> tuple[date, str]:
    """'2028' -> (2028-01-01, 'year'); '2028-03' -> (2028-03-01, 'month'); '2028-03-15' -> (..., 'day')."""
    if isinstance(v, date):
        return v, "day"
    s = str(v).strip()
    if re.fullmatch(r"\d{4}", s):
        return date(int(s), 1, 1), "year"
    if re.fullmatch(r"\d{4}-\d{2}", s):
        return date(int(s[:4]), int(s[5:]), 1), "month"
    return date.fromisoformat(s[:10]), "day"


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
    expected: bool = False      # a date the source states as expected / planned, not yet happened
    pub_date_precision: str = "day"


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
            return "lead_only", None, d.get("automated_access", "barred")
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
    return response_text(r, url)


def response_text(r, url: str) -> str:
    """Visible text of an HTML page or a PDF."""
    ctype = r.headers.get("content-type", "")
    if "pdf" in ctype or url.lower().endswith(".pdf"):
        import pymupdf
        doc = pymupdf.open(stream=io.BytesIO(r.content), filetype="pdf")
        return " ".join(p.get_text() for p in doc)
    soup = BeautifulSoup(r.text, "lxml")
    for t in soup(["script", "style", "noscript"]):
        t.decompose()
    return soup.get_text(" ")


def check_value(ch: Change, today: date | None = None) -> tuple[bool, str | None, list[str]]:
    notes = []
    v, e = ch.value, ch.excerpt
    today = today or date.today()
    if ch.field not in PROPOSABLE:
        return False, f"field {ch.field!r} cannot be proposed", notes
    if ch.expected and ch.field not in EXPECTABLE:
        return False, f"{ch.field} cannot be marked expected", notes
    if ch.field in DATE_FIELDS:
        try:
            d, prec = parse_date_value(v)
        except ValueError:
            return False, f"not a date (use YYYY-MM-DD, YYYY-MM or YYYY): {v!r}", notes
        if prec == "day":
            ok, note = tm.date_in(d, e, ch.pub_date)
            if note:
                notes.append(note)
        elif prec == "month":
            ok = tm.month_year_in(d.year, d.month, e)
        else:
            ok = tm.year_in(d.year, e)
        if not ok:
            return False, f"date {v} not found in excerpt", notes
        if ch.expected:
            if not FORWARD_CUE.search(tm.norm(e)):
                return False, "expected date, but the excerpt has no forward-looking wording", notes
        elif d > today:
            return False, "a future date must be marked expected", notes
        return True, None, notes
    if ch.field in NUMBER_FIELDS:
        try:
            x = float(v)
        except (TypeError, ValueError):
            return False, f"not a number: {v!r}", notes
        ok = tm.number_in(x, e, money=ch.field in MONEY_FIELDS, megawatts=ch.field in ("mw_it", "mw_facility"))
        return ok, None if ok else f"number {v} not found in excerpt", notes
    if ch.field in ENUMS:
        cues = ENUMS[ch.field]
        if v not in cues:
            return False, f"{ch.field} must be one of {sorted(cues)}", notes
        if not re.search(cues[v], tm.norm(e)):
            return False, f"excerpt has no wording that supports {ch.field}={v}", notes
        return True, None, notes
    if ch.field == "state":
        name = US_STATES.get(str(v))
        if not name:
            return False, f"state must be a USPS code: {v!r}", notes
        if not (re.search(rf"\b{name.lower()}\b", tm.norm(e)) or re.search(rf"\b{v}\b", e)):
            return False, f"excerpt does not name {name}", notes
        return True, None, notes
    if ch.field == "officials_opposed":
        if v is not True and str(v).lower() != "true":
            return False, "officials_opposed is proposed only as true", notes
        return True, None, notes
    if ch.field == "permits":
        if not isinstance(v, dict) or not {"type", "agency", "status"} <= set(v):
            return False, "a permit needs type, agency and status (date optional)", notes
        if v.get("date"):
            try:
                d = date.fromisoformat(str(v["date"]))
            except ValueError:
                return False, "permit date must be YYYY-MM-DD", notes
            ok, note = tm.date_in(d, e, ch.pub_date)
            if not ok:
                return False, f"permit date {d} not found in excerpt", notes
        if not tm.digits_in_text(" ".join(str(v[k]) for k in ("type", "status")), e):
            return False, "a number in the permit is not in the excerpt", notes
        return True, None, notes
    if ch.field in ("aliases", "opposition_groups") and isinstance(v, list):
        if not v or not all(isinstance(x, str) for x in v):
            return False, f"{ch.field} must be a string or a list of strings", notes
        for x in v:
            if not tm.digits_in_text(x, e) or fuzz.partial_ratio(tm.norm(x), tm.norm(e)) < 85:
                return False, f"value {x!r} not found in excerpt", notes
        return True, None, notes
    if not isinstance(v, (str, bool, int, float)):
        return False, f"{ch.field} must be a single value", notes
    if isinstance(v, str):
        if not tm.digits_in_text(v, e):
            return False, "a number in the value is not in the excerpt", notes
        if ch.field in NAME_FIELDS and fuzz.partial_ratio(tm.norm(v), tm.norm(e)) < 85:
            return False, f"value {v!r} not found in excerpt", notes
    return True, None, notes


def verify(changes: list[Change], fetch: bool = True, client=None, prior: list[Verdict] | None = None,
           classify_fn=None, text_fn=None) -> list[Verdict]:
    """`prior`: facts accepted in earlier runs, as passing Verdicts; they corroborate but are not re-checked.
    `classify_fn` / `text_fn` replace the allowlist lookup and page fetch (used only by the research preview,
    `propose --verify-only`, which stores nothing)."""
    classify_fn = classify_fn or classify
    verdicts: list[Verdict] = []
    cache: dict[str, str | Exception] = {}
    own = client is None and fetch
    client = client or (net.client() if fetch else None)
    try:
        for ch in changes:
            vd = Verdict(change=ch, ok=False, domain=host_of(ch.url))
            cat, tier, access = classify_fn(ch.url)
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
                            cache[ch.url] = text_fn(ch.url) if text_fn else page_text(ch.url, client)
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
    return apply_corroboration(verdicts, prior or [])


def _needs_strict(ch: Change) -> bool:
    return ch.field in STRICT_FIELDS or (ch.field == "status" and str(ch.value) == "stopped")


def _same_value(a: object, b: object) -> bool:
    try:
        return abs(float(a) - float(b)) < 1e-6 * max(1.0, abs(float(a)))
    except (TypeError, ValueError):
        return tm.norm(str(a)) == tm.norm(str(b))


def apply_corroboration(verdicts: list[Verdict], prior: list[Verdict] | None = None) -> list[Verdict]:
    """Strict fields need Tier 1, or two independent passing Tier 2/3 sources with the same value.
    A human-pending change is released if a passing, fetched source corroborates the same value.
    Facts accepted in earlier runs (`prior`) count as corroborating sources."""
    pool = verdicts + list(prior or [])
    for vd in verdicts:
        ch = vd.change
        peers = [o for o in pool if o is not vd and o.ok and o.change.target == ch.target
                 and o.change.field == ch.field and _same_value(o.change.value, ch.value)
                 and o.change.url != ch.url]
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
