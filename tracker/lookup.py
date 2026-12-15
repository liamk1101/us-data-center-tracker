"""Research helpers: a rules-enforcing page fetcher and a record lookup.

`python -m tracker fetch URL` is the only way research agents read web pages. It applies the same rules
as the verification gate before anything is requested:
  * excluded and banned domains are never fetched;
  * a domain whose automated access is barred or unchecked is not fetched, except its terms or legal
    pages with --terms (so the terms can be checked and recorded);
  * robots.txt is checked for our User-Agent and Anthropic's crawlers, on every redirect hop;
  * per-host rate limits and Crawl-delay apply;
  * if a redirect lands on another domain, the text is shown only if that domain passes the same rules.
Text is cached for a day under data/raw/fetch/ (gitignored) so repeat reads do not re-request the page.
"""

from __future__ import annotations

import hashlib
import json
import re
import time
from urllib.parse import urlparse

from tracker.config import MASTER, RAW, REVIEW

FETCH_CACHE = RAW / "fetch"
TERMS_PATH = re.compile(r"terms|legal|condition|\btos\b|user-agreement|polic|privacy|copyright|disclaimer|robots\.txt", re.I)


TERMS_DIR = REVIEW / "terms"


def terms_finding(host: str) -> dict | None:
    """A terms check recorded by a research run (review/terms/<domain>.json) for host or a parent domain.
    Findings let `fetch` read pages during research; the gate uses only config/sources_allowlist.yaml, so a
    finding takes effect for facts only after a person moves it into the allowlist."""
    parts = host.split(".")
    for i in range(len(parts) - 1):
        f = TERMS_DIR / (".".join(parts[i:]) + ".json")
        if f.exists():
            return json.loads(f.read_text(encoding="utf-8"))
    return None


def _rules(url: str, terms: bool, findings: bool = True) -> tuple[bool, str]:
    from tracker.verify import gate
    cat, tier, access = gate.classify(url)
    host = gate.host_of(url)
    if findings and cat in ("unlisted", "tier") and access == "unknown":
        tf = terms_finding(host)
        if tf:
            cat, tier, access = "terms-checked", tf.get("tier"), tf["automated_access"]
    label = f"{host}: {cat}" + (f", tier {tier}" if tier else "") + f", automated access {access}"
    if cat in ("excluded", "banned"):
        return False, f"REFUSED {label}. Never used, not even as a lead."
    terms_page = terms and bool(TERMS_PATH.search(urlparse(url).path or ""))
    if access == "allowed":
        note = " LEAD-ONLY: use to find documents; never cite." if cat == "lead_only" else ""
        note += " DISCOVERY: never cite." if cat == "discovery" else ""
        return True, label + note
    if terms_page:
        return True, label + " (terms page, read to check the publisher's terms)"
    return False, (f"REFUSED {label}. Pages on this domain are not fetched automatically. Check its terms with "
                   f"`fetch --terms <its terms page URL>` and report what they say, or cite the page by link "
                   f"for human review.")


def fetch(url: str, terms: bool = False, max_age_s: int = 86400, findings: bool = True) -> tuple[bool, str, str]:
    """-> (ok, header, text). ok False means nothing was shown (refused or failed).
    findings=False (the daily job) ignores unreviewed terms findings: only the allowlist counts."""
    import httpx

    from tracker import net
    from tracker.verify import gate
    ok, head = _rules(url, terms, findings)
    if not ok:
        return False, head, ""
    FETCH_CACHE.mkdir(parents=True, exist_ok=True)
    key = FETCH_CACHE / (hashlib.sha1(url.encode()).hexdigest() + ".json")
    if key.exists() and time.time() - key.stat().st_mtime < max_age_s:
        hit = json.loads(key.read_text(encoding="utf-8"))
        if "links" in hit:               # entries saved before links were recorded are read again
            return True, hit["header"] + " (cached)", hit["text"]
    try:
        with net.client() as c:
            r = net.get(url, c)
            final = str(r.url)
            if gate.host_of(final) != gate.host_of(url):
                ok2, head2 = _rules(final, terms, findings)
                if not ok2:
                    return False, f"{head}\nRedirected to {final}\n{head2}", ""
                head += f"\nRedirected to {final}: cite the final URL. {head2}"
            if r.status_code >= 400:
                return False, f"{head}\nHTTP {r.status_code}", ""
            text = " ".join(gate.response_text(r, final).split())
            links = page_links(r, final)
    except PermissionError as ex:
        return False, f"{head}\nREFUSED: {ex}. Cite by link for human review.", ""
    except (httpx.HTTPError, OSError) as ex:
        return False, f"{head}\nFAILED: {ex!r}"[:500], ""
    tmp = key.with_suffix(".tmp")
    tmp.write_text(json.dumps({"url": url, "header": head, "text": text, "links": links}, ensure_ascii=False), encoding="utf-8")
    tmp.replace(key)
    return True, head, text


def page_links(r, url: str) -> list[list[str]]:
    """[text, absolute URL] for every link on an HTML page (to navigate agenda and document indexes)."""
    ctype = r.headers.get("content-type", "")
    if "html" not in ctype:
        return []
    from urllib.parse import urljoin

    from bs4 import BeautifulSoup
    out, seen = [], set()
    for a in BeautifulSoup(r.text, "lxml").find_all("a", href=True):
        href = urljoin(url, a["href"])
        if href.startswith(("http://", "https://")) and href not in seen:
            seen.add(href)
            out.append([" ".join(a.get_text(" ").split())[:120], href])
    return out


def cached_links(url: str) -> list[list[str]]:
    key = FETCH_CACHE / (hashlib.sha1(url.encode()).hexdigest() + ".json")
    return json.loads(key.read_text(encoding="utf-8")).get("links", []) if key.exists() else []


def cached_text(url: str) -> str | None:
    key = FETCH_CACHE / (hashlib.sha1(url.encode()).hexdigest() + ".json")
    return json.loads(key.read_text(encoding="utf-8"))["text"] if key.exists() else None


def preview_classify(url: str):
    """The gate's classification, with this run's terms findings applied (research preview only)."""
    from tracker.verify import gate
    cat, tier, access = gate.classify(url)
    if cat in ("unlisted", "tier") and access == "unknown":
        tf = terms_finding(gate.host_of(url))
        if tf:
            return "tier", tf.get("tier"), tf["automated_access"]
    return cat, tier, access


def grep(text: str, pattern: str, width: int = 300, limit: int = 30) -> list[str]:
    out = []
    for m in re.finditer(pattern, text, re.I):
        a, b = max(0, m.start() - width), min(len(text), m.end() + width)
        out.append(("..." if a else "") + text[a:b] + ("..." if b < len(text) else ""))
        if len(out) >= limit:
            break
    return out


def records(state: str | None = None, statuses: set[str] | None = None, query: str | None = None,
            near: tuple[float, float, float] | None = None) -> list[dict]:
    import math

    from tracker.store import read_jsonl

    def dist_m(la1, lo1, la2, lo2):
        la1, lo1, la2, lo2 = map(math.radians, (la1, lo1, la2, lo2))
        h = math.sin((la2 - la1) / 2) ** 2 + math.cos(la1) * math.cos(la2) * math.sin((lo2 - lo1) / 2) ** 2
        return 2 * 6371000 * math.asin(math.sqrt(h))
    rows = []
    for p in read_jsonl(MASTER / "projects.jsonl"):
        if state and p["state"] != state:
            continue
        if statuses and p["status"] not in statuses:
            continue
        if query:
            hay = " ".join(str(p.get(k) or "") for k in ("name", "developer", "operator", "owner", "end_user",
                                                           "municipality", "county", "address")) + " " + " ".join(p.get("aliases") or [])
            if not all(w in hay.lower() for w in query.lower().split()):
                continue
        if near:
            d = dist_m(near[0], near[1], p["lat"], p["lon"])
            if d > near[2] * 1000:
                continue
        rows.append(p)
    return rows


def held_back() -> list[dict]:
    """Records held back from the map. Most have no usable location, so no state: all are listed."""
    path = MASTER / "held_back.json"
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else []


TIER_KINDS = {1: ("government", "company", "utility", "grid_operator", "court"), 3: ("news",)}


def record_terms(domain: str, publisher: str, tier: int, kind: str, access: str, terms_url: str | None,
                 evidence: str) -> dict:
    """Record a terms-of-use check. robots.txt is checked here too: a disallow (for us or Anthropic's
    crawlers) makes the domain barred whatever the terms say."""
    from datetime import date

    from tracker import net
    from tracker.verify import gate
    domain = domain.lower().removeprefix("www.")
    cat, _, _ = gate.classify(f"https://{domain}/")
    if cat in ("excluded", "banned"):
        raise ValueError(f"{domain} is {cat}; it cannot be added")
    if tier not in TIER_KINDS or kind not in TIER_KINDS[tier]:
        raise ValueError(f"tier {tier} sources must be one of {TIER_KINDS.get(tier)}; Tier 2 is datasets only")
    if access not in ("allowed", "barred", "unknown"):
        raise ValueError("access must be allowed, barred or unknown")
    robots = "allows"
    with net.client() as c:
        for base in (f"https://{domain}/", f"https://www.{domain}/"):
            try:
                if not net.robots_allows(base, c):
                    robots = "disallows (our User-Agent or Anthropic's crawlers)"
                    break
            except Exception as ex:   # noqa: BLE001
                robots = f"could not be read ({ex.__class__.__name__})"
    if robots != "allows" and access == "allowed" and not robots.startswith("could not"):
        access = "barred"
    finding = {"domain": domain, "publisher": publisher, "tier": tier, "kind": kind, "automated_access": access,
               "terms_url": terms_url, "evidence": evidence, "robots_txt": robots,
               "checked": date.today().isoformat(), "status": "pending allowlist review"}
    TERMS_DIR.mkdir(parents=True, exist_ok=True)
    out = TERMS_DIR / f"{domain}.json"
    tmp = out.with_suffix(".tmp")
    tmp.write_text(json.dumps(finding, indent=1, ensure_ascii=False), encoding="utf-8")
    tmp.replace(out)
    return finding


def approve_terms(domain: str, note: str | None = None) -> str:
    """Move a reviewed terms finding into config/sources_allowlist.yaml (one flow-style line), replacing any
    existing entry for the domain. Run by the person reviewing findings, never by a research run."""
    import yaml

    from tracker.config import ROOT
    f = TERMS_DIR / f"{domain}.json"
    tf = json.loads(f.read_text(encoding="utf-8"))
    path = ROOT / "config" / "sources_allowlist.yaml"
    lines = path.read_text(encoding="utf-8").split("\n")
    # Drop an existing entry for the domain (flow style, or block style up to the next item).
    out, skip = [], False
    for ln in lines:
        st = ln.strip()
        if skip:
            if st.startswith("- ") or (st and len(ln) - len(ln.lstrip()) <= 4):
                skip = False
            else:
                continue
        if st.startswith(("- {domain: " + domain + ",", "- domain: " + domain)) and (
                st == "- domain: " + domain or st.startswith("- {")):
            skip = not st.startswith("- {")
            continue
        out.append(ln)
    lines = out
    text = (note or tf["evidence"]).replace('"', "'")
    entry = (f'    - {{domain: {domain}, automated_access: {tf["automated_access"]}, notes: "{tf["publisher"]}. '
             f'{text} robots.txt {tf["robots_txt"]}. Checked {tf["checked"]}."}}')
    if tf["tier"] == 3:
        anchor = "  # Further outlets"
    elif tf["kind"] == "company":
        anchor = "tier2:"
    else:
        anchor = "  # Company press-release"
    i = next(k for k, ln in enumerate(lines) if ln.startswith(anchor))
    if anchor == "tier2:":
        while lines[i - 1].strip() == "":
            i -= 1
    lines.insert(i, entry)
    new = "\n".join(lines)
    yaml.safe_load(new)          # must still parse
    path.write_text(new, encoding="utf-8")
    tf["status"] = "added to allowlist"
    f.write_text(json.dumps(tf, indent=1, ensure_ascii=False), encoding="utf-8")
    return entry
