"""Repo paths and config loading."""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
CONFIG = ROOT / "config"
DATA = ROOT / "data"
RAW = DATA / "raw"            # gitignored: re-fetchable downloads
MASTER = DATA / "master"      # committed: canonical JSONL store
PUBLISHED = DATA / "published"
REVIEW = ROOT / "review"
WEB = ROOT / "web"


@lru_cache
def contact() -> dict:
    with open(CONFIG / "contact.yaml", encoding="utf-8") as f:
        return yaml.safe_load(f)


@lru_cache
def allowlist() -> dict:
    with open(CONFIG / "sources_allowlist.yaml", encoding="utf-8") as f:
        return yaml.safe_load(f)


def user_agent() -> str:
    c = contact()
    email = c.get("contact_email")
    if not email:
        raise RuntimeError("config/contact.yaml has no contact_email; refusing to send requests without one.")
    org = c.get("organization") or "unknown organization"
    product = c.get("user_agent_product", "us-data-center-tracker")
    return f"{product}/0.1 (+https://github.com/liamk1101/us-data-center-tracker; {org}; {email})"


def excluded_map_keys() -> set[str]:
    """Dataset keys of the map elements a person has ruled out (config/map_exclusions.yaml)."""
    with open(CONFIG / "map_exclusions.yaml", encoding="utf-8") as f:
        elements = [e["element"] for e in yaml.safe_load(f)["elements"]]
    keys = set()
    for el in elements:
        kind, num = el.split("/")
        keys.add(f"osm:{el}")
        keys.update(f"pnnl:{k}/{num}" for k in (("point",) if kind == "node" else ("building", "campus")))
    return keys
