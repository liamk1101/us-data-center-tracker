"""Master store: committed JSONL files under data/master/ (diffable in git), loaded into pydantic models.

Layout:
  sources.jsonl        one Source per line
  change_log.jsonl     every applied field change (pipeline, research_run, human)
  research_facts.jsonl verified facts applied on top of the dataset layer (from the propose gate)
  id_registry.json     dataset element key -> project id (keeps ids stable across rebuilds)
  projects.jsonl       built projects (output of the build; committed so changes show in diffs)
"""

from __future__ import annotations

import hashlib
import json
from datetime import date, datetime
from pathlib import Path
from typing import Iterable, TypeVar

from pydantic import BaseModel

from tracker.config import MASTER
from tracker.models import Source

T = TypeVar("T", bound=BaseModel)

SOURCES = MASTER / "sources.jsonl"
CHANGE_LOG = MASTER / "change_log.jsonl"
RESEARCH_FACTS = MASTER / "research_facts.jsonl"
ID_REGISTRY = MASTER / "id_registry.json"
PROJECTS = MASTER / "projects.jsonl"


def _default(o):
    if isinstance(o, (date, datetime)):
        return o.isoformat()
    raise TypeError(type(o))


def dumps(obj) -> str:
    if isinstance(obj, BaseModel):
        obj = obj.model_dump(mode="json")
    return json.dumps(obj, sort_keys=True, ensure_ascii=False, default=_default)


def read_jsonl(path: Path, model: type[T] | None = None) -> list:
    if not path.exists():
        return []
    out = []
    with open(path, encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line:
                d = json.loads(line)
                out.append(model.model_validate(d) if model else d)
    return out


def write_jsonl(path: Path, items: Iterable, key=None) -> None:
    items = list(items)
    if key:
        items.sort(key=key)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    with open(tmp, "w", encoding="utf-8", newline="\n") as f:
        for it in items:
            f.write(dumps(it) + "\n")
    tmp.replace(path)


def stable_id(key: str, prefix: str = "dc-") -> str:
    h = hashlib.sha1(key.encode("utf-8")).digest()
    import base64

    return prefix + base64.b32encode(h).decode("ascii").lower()[:10]


class SourceRegistry:
    """Loads, de-duplicates and saves Source records."""

    def __init__(self) -> None:
        self.by_id: dict[str, Source] = {s.id: s for s in read_jsonl(SOURCES, Source)}

    def add(self, s: Source) -> str:
        existing = self.by_id.get(s.id)
        # Documents keep their first record (retrieval date, excerpt). Dataset and geocoder sources are
        # defined in code, so corrections to their metadata replace the stored copy.
        if existing is None or (s.kind != "document" and existing != s):
            self.by_id[s.id] = s
        return s.id

    def get(self, sid: str) -> Source:
        return self.by_id[sid]

    def save(self) -> None:
        write_jsonl(SOURCES, self.by_id.values(), key=lambda s: s.id)


def load_registry() -> dict[str, str]:
    return json.loads(ID_REGISTRY.read_text(encoding="utf-8")) if ID_REGISTRY.exists() else {}


def save_registry(reg: dict[str, str]) -> None:
    ID_REGISTRY.parent.mkdir(parents=True, exist_ok=True)
    ID_REGISTRY.write_text(json.dumps(reg, sort_keys=True, indent=0, ensure_ascii=False), encoding="utf-8")
