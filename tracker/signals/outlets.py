"""Which outlets a signal may come from.

  * in config/sources_allowlist.yaml (Tier 1 or 3): reviewed for citing facts;
  * in config/news_outlets.yaml: established news organizations whose headlines may be listed as unverified
    signals. Their articles are not opened by the daily job, and listing one does not make it citable;
  * anything else: kept as an unreviewed lead for the research run and never shown on the site;
  * excluded and banned sites: dropped.
"""

from __future__ import annotations

from dataclasses import dataclass
from functools import lru_cache

import yaml

from tracker.config import CONFIG
from tracker.verify import gate


@dataclass(frozen=True)
class Outlet:
    domain: str
    name: str
    tier: int | None
    states: frozenset[str] = frozenset()      # the state or states it covers; empty for national outlets


@lru_cache
def _news() -> tuple[dict[str, frozenset[str]], set[str]]:
    """-> ({domain: states it covers}, ignored domains)"""
    d = yaml.safe_load((CONFIG / "news_outlets.yaml").read_text(encoding="utf-8"))
    out = {x: frozenset() for x in d["national"]}
    out.update({x: frozenset(sts) for x, sts in d["regional"].items()})
    out.update({x: frozenset([st]) for st, xs in d["home_state"].items() for x in xs})
    return out, set(d["ignored"])


def outlet_of(url: str, domain: str | None = None) -> Outlet | None:
    """None when the site must not be used at all. Outlets are shown by their domain."""
    host = gate.host_of(url)
    cat, tier, _ = gate.classify(url)
    if cat in ("excluded", "banned", "discovery"):
        return None
    news, ignored = _news()
    parts = host.split(".")
    names = [".".join(parts[i:]) for i in range(len(parts) - 1)]
    if any(n in ignored for n in names):
        return None
    for n in names:
        if n in news:
            return Outlet(n, n, tier if cat == "tier" else 3, news[n])
    if cat == "tier" and tier in (1, 3):
        return Outlet(host, host, tier)
    return Outlet(host, domain or host, None)
