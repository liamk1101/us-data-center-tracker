"""Polite HTTP: descriptive User-Agent with contact, per-host rate limit, robots.txt checks."""

from __future__ import annotations

import json
import os
import time
import urllib.robotparser
from pathlib import Path
from urllib.parse import urlparse

import httpx

from tracker.config import user_agent

# Minimum seconds between requests to the same host. Hosts not listed use DEFAULT_DELAY.
HOST_DELAY = {
    "www.sec.gov": 0.25,      # SEC fair-access limit is 10 requests/second; this keeps us at 4
    "data.sec.gov": 0.25,
    "efts.sec.gov": 0.25,
    "api.gdeltproject.org": 5.0,
    "data.gdeltproject.org": 0.5,       # static files, no limit stated
    "download.geofabrik.de": 1.0,
}
DEFAULT_DELAY = 2.0

_last_request: dict[str, float] = {}
_robots: dict[str, urllib.robotparser.RobotFileParser | None] = {}
AI_AGENTS = ("ClaudeBot", "anthropic-ai", "Claude-Web")


def client(timeout: float = 60.0) -> httpx.Client:
    return httpx.Client(
        headers={"User-Agent": user_agent()},
        timeout=timeout,
        follow_redirects=True,
    )


_RATE_DIR = Path(__file__).resolve().parent.parent / "data" / "raw" / "ratelimit"
_ROBOTS_DIR = Path(__file__).resolve().parent.parent / "data" / "raw" / "robots"    # cached one day


def _wait(host: str) -> None:
    """Per-host spacing shared by every process on this machine (parallel research runs and the daily
    job), so running several at once never multiplies the request rate to one host."""
    delay = HOST_DELAY.get(host, DEFAULT_DELAY)
    _RATE_DIR.mkdir(parents=True, exist_ok=True)
    stamp = _RATE_DIR / (host.replace(":", "_") + ".t")
    lock = stamp.with_suffix(".lock")
    deadline = time.time() + 120
    while True:                                   # spin lock: O_EXCL create is atomic on every platform
        try:
            fd = os.open(lock, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
            os.close(fd)
            break
        except FileExistsError:
            try:
                if time.time() - lock.stat().st_mtime > 60:     # stale lock from a killed process
                    lock.unlink(missing_ok=True)
                    continue
            except FileNotFoundError:
                continue
            if time.time() > deadline:
                raise TimeoutError(f"rate-limit lock for {host} held too long")
            time.sleep(0.05)
    try:
        try:
            last = float(stamp.read_text(encoding="utf-8"))
        except (FileNotFoundError, ValueError):
            last = 0.0
        remaining = delay - (time.time() - last)
        if remaining > 0:
            time.sleep(remaining)
        stamp.write_text(repr(time.time()))
    finally:
        lock.unlink(missing_ok=True)
    _last_request[host] = time.monotonic()


def robots_allows(url: str, c: httpx.Client) -> bool:
    """True if robots.txt allows our User-Agent to fetch url. A missing robots.txt allows."""
    p = urlparse(url)
    base = f"{p.scheme}://{p.netloc}"
    if base not in _robots:
        rp = urllib.robotparser.RobotFileParser()
        cache = _ROBOTS_DIR / (base.replace("://", "_").replace(":", "_").replace("/", "_") + ".json")
        hit = None
        if cache.exists() and time.time() - cache.stat().st_mtime < 86400:
            try:
                hit = json.loads(cache.read_text(encoding="utf-8"))
            except ValueError:
                hit = None
        if hit is None:
            try:
                _wait(p.netloc)
                r = c.get(base + "/robots.txt")
                hit = {"status": r.status_code, "text": r.text if r.status_code < 400 else ""}
            except httpx.HTTPError:
                hit = {"status": None, "text": ""}
            if hit["status"] is not None:          # network errors are not cached
                _ROBOTS_DIR.mkdir(parents=True, exist_ok=True)
                tmp = cache.with_suffix(".tmp")
                tmp.write_text(json.dumps(hit), encoding="utf-8")
                tmp.replace(cache)
        if hit["status"] in (401, 403):
            rp.disallow_all = True                 # access to robots.txt refused: treat as disallowed
        elif hit["status"] is None or hit["status"] >= 400:
            rp = None
        else:
            rp.parse(hit["text"].splitlines())
        _robots[base] = rp
    rp = _robots[base]
    if rp is None:
        return True
    # This pipeline is AI-assisted, so rules a site sets for Anthropic's crawlers are honored too.
    agents = [user_agent(), *AI_AGENTS]
    delay = max((rp.crawl_delay(a) or 0) for a in agents)
    if delay:
        HOST_DELAY[p.netloc] = max(HOST_DELAY.get(p.netloc, DEFAULT_DELAY), float(delay))
    return all(rp.can_fetch(a, url) for a in agents)


def get(url: str, c: httpx.Client, max_hops: int = 5, **kw) -> httpx.Response:
    """GET with robots.txt checked on the first URL and on every redirect hop (a redirect to a host
    whose robots.txt disallows us is never followed). The final URL is response.url."""
    for _ in range(max_hops + 1):
        if not robots_allows(url, c):
            raise PermissionError(f"robots.txt disallows {url}")
        _wait(urlparse(url).netloc)
        r = c.get(url, follow_redirects=False, **kw)
        if r.is_redirect and r.headers.get("location"):
            url = str(r.url.join(r.headers["location"]))
            continue
        return r
    raise httpx.TooManyRedirects(f"more than {max_hops} redirects from {url}")


def download(url: str, dest: Path, c: httpx.Client) -> Path:
    """Stream url to dest (atomic rename). Returns dest."""
    if not robots_allows(url, c):
        raise PermissionError(f"robots.txt disallows {url}")
    _wait(urlparse(url).netloc)
    dest.parent.mkdir(parents=True, exist_ok=True)
    tmp = dest.with_suffix(dest.suffix + ".tmp")
    with c.stream("GET", url) as r:
        r.raise_for_status()
        with open(tmp, "wb") as f:
            for chunk in r.iter_bytes(1 << 20):
                f.write(chunk)
    tmp.replace(dest)
    return dest
