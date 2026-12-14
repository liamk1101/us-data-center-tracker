"""Polite HTTP: descriptive User-Agent with contact, per-host rate limit, robots.txt checks."""

from __future__ import annotations

import time
import urllib.robotparser
from pathlib import Path
from urllib.parse import urlparse

import httpx

from tracker.config import user_agent

# Minimum seconds between requests to the same host. Hosts not listed use DEFAULT_DELAY.
HOST_DELAY = {
    "www.sec.gov": 0.2,
    "data.sec.gov": 0.2,
    "api.gdeltproject.org": 5.0,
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


def _wait(host: str) -> None:
    delay = HOST_DELAY.get(host, DEFAULT_DELAY)
    last = _last_request.get(host)
    if last is not None:
        remaining = delay - (time.monotonic() - last)
        if remaining > 0:
            time.sleep(remaining)
    _last_request[host] = time.monotonic()


def robots_allows(url: str, c: httpx.Client) -> bool:
    """True if robots.txt allows our User-Agent to fetch url. A missing robots.txt allows."""
    p = urlparse(url)
    base = f"{p.scheme}://{p.netloc}"
    if base not in _robots:
        rp = urllib.robotparser.RobotFileParser()
        try:
            _wait(p.netloc)
            r = c.get(base + "/robots.txt")
            if r.status_code in (401, 403):
                rp.disallow_all = True            # access to robots.txt refused: treat as disallowed
            elif r.status_code >= 400:
                rp = None
            else:
                rp.parse(r.text.splitlines())
        except httpx.HTTPError:
            rp = None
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


def get(url: str, c: httpx.Client, **kw) -> httpx.Response:
    if not robots_allows(url, c):
        raise PermissionError(f"robots.txt disallows {url}")
    _wait(urlparse(url).netloc)
    return c.get(url, **kw)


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
