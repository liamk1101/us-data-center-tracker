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
MONTH_ABBR = ["jan", "feb", "mar", "apr", "may", "june?", "july?", "aug", "sept?", "oct", "nov", "dec"]   # regexes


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
    if not float(x).is_integer():
        out.add(f"{x:.2f}")                       # "12.10" for 12.1
    return sorted(out, key=len, reverse=True)


def number_patterns(v: float, money: bool = False) -> list[str]:
    """Regexes; any one appearing in the excerpt counts as the number being stated."""
    pats = []
    for scale, words in ((1e9, r"(billion|bn|b)\b"), (1e6, r"(million|mil|m)\b"), (1e3, r"(thousand|k)\b")):
        if abs(v) >= scale / 10:                  # "0.68 million" for 680,000
            q = v / scale
            for s in _fmt_num(round(q, 3)):
                pats.append(r"\$?\s?" + re.escape(s) + r"\s?" + words)
    for s in _fmt_num(v):
        pats.append(r"(?<![\d.,])\$?" + re.escape(s) + r"(?!\d|,\d|\.\d)")   # a trailing comma is punctuation
    return pats


_UNITS = {w: i for i, w in enumerate("zero one two three four five six seven eight nine ten eleven twelve thirteen "
                                       "fourteen fifteen sixteen seventeen eighteen nineteen".split())}
_TENS = {w: 10 * i for i, w in enumerate("_ _ twenty thirty forty fifty sixty seventy eighty ninety".split()) if w != "_"}
_SCALES = {"hundred": 100, "thousand": 1e3, "million": 1e6, "billion": 1e9}


def spelled_numbers(e: str) -> list[float]:
    """Values of spelled-out numbers in text: "three billion" -> 3e9, "two hundred fifty" -> 250,
    "a half billion"/"half a billion" -> 5e8."""
    out = []
    toks = re.findall(r"[a-z]+", e)
    i = 0
    while i < len(toks):
        total, cur, used = 0.0, 0.0, False
        j = i
        while j < len(toks):
            t = toks[j]
            if t in _UNITS:
                cur += _UNITS[t]
            elif t in _TENS:
                cur += _TENS[t]
            elif t == "hundred" and used:
                cur *= 100
            elif t in _SCALES and t != "hundred" and used:
                total += cur * _SCALES[t]
                cur = 0
            elif t == "and" and used:
                j += 1
                continue
            else:
                break
            used = True
            j += 1
        if used:
            out.append(total + cur)
            i = j
        else:
            i += 1
    for m in re.finditer(r"\b(a half|half an?|half) (billion|million)\b", e):
        out.append(0.5 * _SCALES[m.group(2)])
    return out


def number_in(v: float, excerpt: str, money: bool = False, megawatts: bool = False) -> bool:
    e = norm(excerpt)
    if any(abs(x - v) < 1e-6 * max(1.0, abs(v)) for x in spelled_numbers(e)):
        return True
    if megawatts and v >= 1000 and re.search(r"gigawatt|\bgw\b", e) and any(
            abs(x * 1000 - v) < 1e-6 * v for x in spelled_numbers(e)):
        return True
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
    day = rf"0?{d.day}"            # "June 9" and "June 09"
    md = [
        rf"\b{m_full}\s+{day}(st|nd|rd|th)?\b", rf"\b{m_abbr}\.?\s+{day}(st|nd|rd|th)?\b",
        rf"\b{day}(st|nd|rd|th)?\s+(of\s+)?({m_full}|{m_abbr}\.?)\b",
    ]
    numeric = [rf"\b0?{d.month}[/-]0?{d.day}[/-]({d.year}|{str(d.year)[2:]})\b", rf"\b{d.isoformat()}\b",
               rf"\b{day}(st|nd|rd|th)?\s+day\s+of\s+({m_full}|{m_abbr}\.?),?\s+({d.year}|\w+ thousand \w+)"]
    if re.search(rf"\b{day}(st|nd|rd|th)?\s+day\s+of\s+({m_full}|{m_abbr}\.?)\b", e) and str(d.year) in e:
        return True, None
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


def month_year_in(year: int, month: int, excerpt: str) -> bool:
    """Month and year both appear ("March 2028", "Mar. 2028", "3/2028", "2028-03")."""
    e = norm(excerpt)
    m_full, m_abbr = MONTHS[month - 1], MONTH_ABBR[month - 1]
    pats = [rf"\b({m_full}|{m_abbr}\.?),?\s+(of\s+)?{year}\b", rf"\b0?{month}/{year}\b", rf"\b{year}-{month:02d}\b"]
    return any(re.search(p, e) for p in pats)


def year_in(year: int, excerpt: str) -> bool:
    return re.search(rf"(?<!\d){year}(?!\d)", norm(excerpt)) is not None
