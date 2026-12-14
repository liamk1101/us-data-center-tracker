"""Deterministic text checks used by the verification gate."""

from __future__ import annotations

import re
import unicodedata
from datetime import date

_TRANS = str.maketrans({
    "‘": "'", "’": "'", "“": '"', "”": '"', "–": "-", "—": "-", "−": "-",
    " ": " ", " ": " ", " ": " ", "­": "",
})

MONTHS = ["january", "february", "march", "april", "may", "june", "july", "august", "september", "october",
          "november", "december"]
MONTH_ABBR = ["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"]


def norm(s: str) -> str:
    s = unicodedata.normalize("NFKC", s).translate(_TRANS).lower()
    return re.sub(r"\s+", " ", s).strip()


def squash(s: str) -> str:
    return re.sub(r"[^a-z0-9]+", "", norm(s))


def excerpt_on_page(excerpt: str, page_text: str) -> bool:
    """Exact match after normalizing case, whitespace, quotes and dashes; then ignoring punctuation."""
    e, p = norm(excerpt), norm(page_text)
    if e and e in p:
        return True
    se = squash(excerpt)
    return len(se) >= 20 and se in squash(page_text)


def word_count(s: str) -> int:
    return len(re.findall(r"\S+", s))


def _fmt_num(x: float) -> list[str]:
    out = set()
    if float(x).is_integer():
        i = int(x)
        out |= {str(i), f"{i:,}"}
    out |= {f"{x:g}", f"{x:.1f}", f"{x:.2f}".rstrip("0").rstrip(".")}
    return sorted(out, key=len, reverse=True)


def number_patterns(v: float, money: bool = False) -> list[str]:
    """Regexes; any one appearing in the excerpt counts as the number being stated."""
    pats = []
    for scale, words in ((1e9, r"(billion|bn|b)\b"), (1e6, r"(million|mil|m)\b"), (1e3, r"(thousand|k)\b")):
        if abs(v) >= scale:
            q = v / scale
            for s in _fmt_num(round(q, 3)):
                pats.append(r"\$?\s?" + re.escape(s) + r"\s?" + words)
    for s in _fmt_num(v):
        pats.append(r"(?<![\d.,])\$?" + re.escape(s) + r"(?![\d,]|\.\d)")
    return pats


def number_in(v: float, excerpt: str, money: bool = False, megawatts: bool = False) -> bool:
    e = norm(excerpt)
    if any(re.search(p, e) for p in number_patterns(v, money)):
        return True
    if megawatts and v >= 1000:                 # "1-gigawatt" / "1.2 GW" stated for a value in MW
        for s in _fmt_num(round(v / 1000, 3)):
            if re.search(r"(?<![\d.])" + re.escape(s) + r"[\s-]?(gigawatts?|gw)\b", e):
                return True
    return False


def date_in(d: date, excerpt: str, pub_date: date | None = None) -> tuple[bool, str | None]:
    """Month and day must appear. Year must appear too, unless the excerpt states no year and the
    source's publication year equals the date's year (then a note is returned)."""
    e = norm(excerpt)
    m_full, m_abbr = MONTHS[d.month - 1], MONTH_ABBR[d.month - 1]
    day = str(d.day)
    md = [
        rf"\b{m_full}\s+{day}(st|nd|rd|th)?\b", rf"\b{m_abbr}\.?\s+{day}(st|nd|rd|th)?\b",
        rf"\b{day}(st|nd|rd|th)?\s+(of\s+)?({m_full}|{m_abbr}\.?)\b",
    ]
    numeric = [rf"\b0?{d.month}/0?{d.day}/({d.year}|{str(d.year)[2:]})\b", rf"\b{d.isoformat()}\b"]
    if any(re.search(p, e) for p in numeric):
        return True, None
    if not any(re.search(p, e) for p in md):
        return False, None
    if str(d.year) in e:
        return True, None
    if not re.search(r"\b(19|20)\d{2}\b", e) and pub_date and pub_date.year == d.year:
        return True, "year taken from the source's publication date"
    return False, None


def digits_in_text(value: str, excerpt: str) -> bool:
    """Every run of digits in a text value must appear in the excerpt."""
    e = norm(excerpt)
    return all(re.search(rf"(?<!\d){re.escape(n)}(?!\d)", e) for n in re.findall(r"\d+(?:[.,]\d+)*", value))
