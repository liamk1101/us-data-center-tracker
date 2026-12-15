"""Signals: unverified news and government-page hits (brief section 6.1). Leads, never facts.

A signal never changes a project's fields or its risk score. It is shown as "unverified" until a research
run reads the document and either proposes a sourced change or closes the signal.
"""

from __future__ import annotations

import hashlib
import re
from datetime import date, datetime
from typing import Literal
from urllib.parse import parse_qsl, urlencode, urlparse

from pydantic import BaseModel, ConfigDict, Field

KeywordClass = Literal["stop", "approval", "construction", "policy", "other"]


class Signal(BaseModel):
    model_config = ConfigDict(extra="forbid")
    id: str
    url: str
    outlet: str                                   # publisher name when known, else the domain
    domain: str
    date: date                                    # publication or first-seen date reported by the feed or scan
    headline: str
    keyword_class: KeywordClass
    kind: Literal["news", "government_page"]
    found_by: Literal["gdelt", "rss", "watchlist"]
    tier: int | None = None                       # the outlet's tier in the allowlist; None = not reviewed
    state: str | None = None
    place: str | None = None                      # the county or town the signal is about, when recognized
    matched_project_ids: list[str] = Field(default_factory=list)
    match_confidence: float | None = None
    match_rule: str | None = None
    first_seen: datetime
    status: Literal["open", "resolved"] = "open"
    resolution: Literal["applied", "no_change", "not_relevant", "duplicate", "expired"] | None = None
    resolved_at: datetime | None = None
    resolution_note: str | None = None


TRACKING = re.compile(r"^(utm_|fbclid$|gclid$|mc_|cmpid$|ocid$|ref$|src$|outputType$|taid$)", re.I)


def norm_url(url: str) -> str:
    """One form per article, so the same story found twice is one signal."""
    p = urlparse(url.strip())
    q = urlencode([(k, v) for k, v in parse_qsl(p.query) if not TRACKING.match(k)])
    host = (p.hostname or "").lower().removeprefix("www.").removeprefix("amp.")
    path = re.sub(r"/amp/?$", "/", p.path).rstrip("/")
    return f"https://{host}{path}" + (f"?{q}" if q else "")


def signal_id(url: str, suffix: str = "") -> str:
    """suffix tells apart repeat signals on one address (a watched page that changes again)."""
    return "sig-" + hashlib.sha1((norm_url(url) + suffix).encode("utf-8")).hexdigest()[:12]


def clean_headline(text: str) -> str:
    """Undo the feed's spacing around punctuation and drop a trailing site name."""
    t = " ".join((text or "").split())
    t = re.sub(r"\s+([,.;:?!%)\]’'])", r"\1", t)
    t = re.sub(r"([(\[$])\s+", r"\1", t)
    t = re.sub(r"(\w)\s*-\s+(?=\w+\b)(?<=\w - )", r"\1-", t)
    parts = re.split(r"\s+[|–—]\s+|\s+-\s+(?=[A-Z][\w.&' ]{2,40}$)", t)
    if len(parts) > 1 and len(parts[0].split()) >= 4:
        t = parts[0]
    return t[:200].strip()


# --- What a headline says happened -------------------------------------------------------------------------

DATA_CENTER = re.compile(r"\bdata[\s-]?cent(?:er|re)s?\b|\bhyperscale\b|\bserver farm\b", re.I)
_POLICY = re.compile(
    r"\b(moratori(?:um|a)|bans?|banned|banning|pauses?|paused|tax (?:break|exemption|incentive|abatement|credit)s?|ordinances?|"
    r"executive order|legislation|lawmakers|(?:house|senate) bill|bills?|statute|zoning (?:code|text|rules?|amendments?)|"
    r"(?:new|stricter|tighter|proposed) (?:rules?|limits?|restrictions?|regulations?|standards?)|regulat\w+|tariffs?|"
    r"ballot (?:measure|question|issue)|referendum)\b", re.I)
_STOP = re.compile(
    r"\b(den(?:y|ies|ied|ial)|reject(?:s|ed|ion)?|turn(?:s|ed)? down|vot(?:e|es|ed) (?:down|against)|shot down|shoots? down|"
    r"withdr(?:aw|aws|awn|ew)|pull(?:s|ed) (?:(?:the )?plug|out|its|their|application|request)|cancel(?:s|ed|led|lation)?|"
    r"scrap(?:s|ped)?|abandon(?:s|ed)?|kill(?:s|ed)|halt(?:s|ed)?|block(?:s|ed)?|void(?:s|ed)?|rescind(?:s|ed)?|"
    r"drop(?:s|ped) (?:plans?|proposal|bid|project|data)|back(?:s|ed)? out|walk(?:s|ed)? away|nix(?:es|ed)?|"
    r"paus(?:es|ed) (?:[\w$.,'’-]+ ){0,4}?(?:construction|work|project|campus)\b(?! (?:applications?|approvals?|reviews?))|"
    r"defeat(?:s|ed)?|terminat(?:es|ed|ion)|won.?t (?:move forward|proceed|be built)|no longer)\b", re.I)
_APPROVAL = re.compile(
    r"\b(approv(?:e|es|ed|al)|green[\s-]?light(?:s|ed)?|ok(?:s|'d|ays|ayed)|clear(?:s|ed)|grant(?:s|ed)|pass(?:es|ed)|"
    r"gives? (?:the )?(?:nod|go-ahead|ok)|advances?)\b", re.I)
_CONSTRUCTION = re.compile(
    r"\b(groundbreaking|br(?:eak|eaks|oke|oken|eaking) ground|under construction|construction (?:begins?|starts?|started|underway|under way)|"
    r"topp(?:ed|ing) out|now building|opens?|opened|comes? online|goes? live|energiz(?:ed|es))\b", re.I)
# "denies eyeing a sale" or "denies claims" is a statement, not a decision.
_STATEMENT = re.compile(r"^\s+(?:\w+ing\b(?!\s+(?:change|request|permit))|(?:any |the |a )?(?:claims?|reports?|rumou?rs?|allegations?|wrongdoing|accusations?|knowledge)\b|that\b|it\b|having\b)", re.I)
# Someone wants, fears or asks for the outcome: it has not happened.
_WISH = re.compile(
    r"\b(urg(?:e|es|ed|ing)|ask(?:s|ed|ing)?|call(?:s|ed|ing)? (?:for|on)|want(?:s|ed)?|demand(?:s|ed|ing)?|push(?:es|ed|ing)?|petition\w*|"
    r"could|may|might|should|would|consider(?:s|ed|ing)?|weigh(?:s|ed|ing)?|propos(?:e|es|ing)|recommend(?:s|ed|ing)?|seek(?:s|ing)?|plan(?:s|ning)? to|"
    r"hope(?:s|d)?|vow(?:s|ed)?|threat\w*|fight(?:s|ing)?|fails? to|refus(?:e|es|ed) to|debat(?:e|es|ed)|set to|to (?:vote|decide)|"
    r"appeal(?:s|ed|ing)?|protest\w*|oppos\w+|concern\w*|if|why|how|what)\b", re.I)
_POLICY_OBJECT = re.compile(r"^\s*(?:[\w$-]+\s+){0,4}?(?:moratori(?:um|a)|bans?|limits?|restrictions?|ordinances?|resolutions?|drafts?|bills?|regulations?|rules?|"
                            r"tax (?:break|exemption|incentive)s?|referendum)\b", re.I)


def named_states(text: str) -> set[str]:
    """States named in a headline ("Virginia" inside "West Virginia" does not count)."""
    from tracker.geocode import STATE_NAMES
    low = text.lower()
    named = {usps for name, usps in STATE_NAMES.items() if name != "washington" and re.search(rf"\b{re.escape(name)}\b", low)}
    if "WV" in named and not re.search(r"(?<!west )\bvirginia\b", low):
        named.discard("VA")
    return named


def classify_headline(text: str) -> KeywordClass:
    """The event a headline reports. "stop" only when it says a project was stopped: a hoped-for, feared
    or pending denial is not one, and rejecting a moratorium is policy news."""
    t = clean_headline(text)
    for m in _STOP.finditer(t):
        before, after = t[:m.start()], t[m.end():]
        if _WISH.search(before) or re.search(r"\bto\s+$", before, re.I):      # "sues to block": not done yet
            continue
        if re.match(r"den(?:y|ies|ied)$", m.group(), re.I) and _STATEMENT.search(after) and not re.match(r"\s+(?:re)?zoning\b", after, re.I):
            continue
        if _POLICY_OBJECT.search(after) or (_POLICY.search(before) and not re.search(
                r"\b(project|rezoning|proposal|application|request|permit|plans?|campus|developer|company)\b", after + before, re.I)):
            return "policy"
        return "stop"
    if _POLICY.search(t):
        return "policy"
    m = _CONSTRUCTION.search(t)
    if m and not _WISH.search(t[:m.start()]):
        return "construction"
    m = _APPROVAL.search(t)
    if m and not _WISH.search(t[:m.start()]):
        return "approval"
    return "other"


# --- What an official document says happened ---------------------------------------------------------------

_ACTION = re.compile(
    r"\b(?:was|were|is|are|been|be|stands?|hereby|voted to|vote to|moved to|motion to|motion for|unanimously|application|request|petition|rezoning|"
    r"case|item|project|board|council|commission)\W+(?:\w+\W+){0,6}?(denied|deny|denial|disapproved|rejected|withdrawn|withdrew|withdraws|"
    r"cancelled|canceled|terminated|rescinded|voided)\b", re.I)
_NOT_YET = re.compile(r"\b(?:may|could|should|would|if|shall be|recommend\w*|consider\w*|request\w* (?:the \w+ )?to|urge\w*|ask\w*|oppos\w+|"
                      r"whether|public comment|spoke|speakers?|residents?|citizens?|approve or deny|approval or denial|denied if)\b", re.I)


def classify_passage(text: str) -> KeywordClass:
    """Class of a passage from minutes, an agenda or an order. "stop" needs an official action and no sign
    that it was only asked for, recommended or possible."""
    if _ACTION.search(text) and not _NOT_YET.search(text):
        return "stop"
    if _POLICY.search(text):
        return "policy"
    if re.search(r"\b(?:was|were|motion to|voted to|unanimously|hereby)\W+(?:\w+\W+){0,6}?(?:approved?|granted)\b", text, re.I) \
            and not _NOT_YET.search(text):
        return "approval"
    return "other"


def passages(text: str, pattern: re.Pattern, width: int = 200, limit: int = 40) -> list[str]:
    """The sentences around each mention, cut at `width` characters either side."""
    out, last = [], -1
    for m in pattern.finditer(text):
        if m.start() < last:
            continue
        a = max(text.rfind(". ", max(0, m.start() - width), m.start()) + 2, m.start() - width, 0)
        b = text.find(". ", m.end(), m.end() + width)
        b = b + 1 if b != -1 else min(len(text), m.end() + width)
        out.append(text[a:b].strip())
        last = b
        if len(out) >= limit:
            break
    return out
