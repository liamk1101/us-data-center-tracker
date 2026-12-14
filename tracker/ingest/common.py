"""Shared shape for dataset features before campus resolution.

A Feature is one element of one dataset (an OSM way, an Atlas row, an Epoch site). Every fact it
carries names its source ids, so provenance survives clustering into projects.
"""

from __future__ import annotations

from dataclasses import dataclass, field


@dataclass
class Fact:
    value: object
    sources: list[str]


@dataclass
class Feature:
    key: str                      # e.g. "osm:way/123", "pnnl:way/123", "epoch:Colossus 2"
    dataset: str                  # "osm" | "pnnl" | "epoch"
    kind: str                     # "point" | "building" | "campus" | "site"
    lat: float
    lon: float
    state: str | None
    facts: dict[str, Fact] = field(default_factory=dict)
    locators: dict[str, str] = field(default_factory=dict)   # source_id -> element-level URL
    area_m2: float | None = None
    polygon_wkb: bytes | None = None
    flags: list[str] = field(default_factory=list)

    def fact(self, name: str):
        f = self.facts.get(name)
        return None if f is None else f.value

    def set(self, name: str, value, *sources: str) -> None:
        if isinstance(value, str):
            value = " ".join(value.split())  # formatting only: collapse runs of whitespace
        if value is None or value == "":
            return
        self.facts[name] = Fact(value, [s for s in sources if s])
