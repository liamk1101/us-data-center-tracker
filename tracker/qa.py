"""Data QA report: python -m tracker qa  ->  review/qa_report.md"""

from __future__ import annotations

import json
from collections import Counter
from datetime import datetime, timezone

from tracker.config import MASTER, PUBLISHED, REVIEW
from tracker.models import Project, fact_fields

OUT = REVIEW / "qa_report.md"


def _load(name, key):
    p = PUBLISHED / name
    return json.loads(p.read_text(encoding="utf-8"))[key] if p.exists() else None


def _json(path, default):
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else default


def table(rows, head):
    out = ["| " + " | ".join(head) + " |", "|" + "---|" * len(head)]
    out += ["| " + " | ".join(str(x) for x in r) + " |" for r in rows]
    return "\n".join(out)


def run() -> str:
    projects = [Project.model_validate(p) for p in (_load("projects.json", "projects") or [])]
    sources = _load("sources.json", "sources") or {}
    held = _json(MASTER / "held_back.json", [])
    pending = _json(REVIEW / "pending_human.json", [])
    rejected = _json(REVIEW / "rejected.json", [])
    now = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")

    by_status = Counter(p.status for p in projects)
    by_prec = Counter(p.location_precision for p in projects)
    by_ds = Counter()
    for p in projects:
        kinds = {k.split(":", 1)[0] for k in p.dataset_keys}
        by_ds[" + ".join(sorted(kinds)) or "research"] += 1
    by_state = Counter(p.state for p in projects)
    fields = Counter(k for p in projects for k in fact_fields(p))
    flagged = [p for p in projects if p.review_flags]
    conflicts = [(p.id, p.name, c.field) for p in projects for c in p.conflicts]
    gaps = [(p.id, k) for p in projects for k in fact_fields(p) if not p.field_sources.get(k)]
    pipe = [p for p in projects if p.status in ("planned", "under_construction")]

    lines = [
        f"# Data QA report", "", f"Generated {now}. {len(projects)} records, {len(sources)} cited sources.", "",
        "## Provenance", "",
        f"- Fields without a source: **{len(gaps)}**" + (f" (e.g. {gaps[:5]})" if gaps else ""),
        f"- Records flagged for human review (possible duplicates): **{len(flagged)}**",
        f"- Fields where sources differ: **{len(conflicts)}**",
        f"- Facts waiting for human confirmation (`python -m tracker review`): **{len(pending)}**",
        f"- Proposed changes rejected by the gate (`review/rejected.json`): **{len(rejected)}**",
        f"- Records held back (no usable location or incomplete): **{len(held)}**", "",
        "## Records by status", "", table(sorted(by_status.items()), ["Status", "Records"]), "",
        "## Records by origin", "", table(sorted(by_ds.items()), ["Datasets", "Records"]), "",
        "## Location precision", "", table(sorted(by_prec.items(), key=lambda kv: str(kv[0])), ["Precision", "Records"]), "",
        f"Approximate locations (hollow dots): {sum(1 for p in projects if p.location_approximate)}", "",
        "## Pipeline coverage", "",
        f"- Pipeline records (planned + under construction): {len(pipe)}",
        f"- With a disclosed cost: {sum(1 for p in pipe if p.cost_disclosed_usd is not None)}",
        f"- With a third-party cost estimate: {sum(1 for p in pipe if p.cost_estimate_usd is not None)}",
        f"- With MW: {sum(1 for p in pipe if (p.mw_facility or p.mw_it) is not None)}", "",
        "## Field fill rates", "",
        table([(k, v, f"{v / max(1, len(projects)):.0%}") for k, v in sorted(fields.items(), key=lambda kv: -kv[1])],
              ["Field", "Records", "Share"]), "",
        "## Records by state", "", table(sorted(by_state.items(), key=lambda kv: (-kv[1], str(kv[0]))), ["State", "Records"]), "",
    ]
    if conflicts:
        lines += ["## Sources differ", "", table(conflicts, ["Id", "Name", "Field"]), ""]
    if flagged:
        lines += ["## Flagged for review", "", table([(p.id, p.name, "; ".join(p.review_flags)) for p in flagged], ["Id", "Name", "Flags"]), ""]
    if held:
        lines += ["## Held back", "", table([(h.get("key"), h.get("name", ""), h.get("reason", "")) for h in held], ["Key", "Name", "Reason"]), ""]
    if rejected:
        lines += ["## Rejected by the gate", "",
                  table([(r["target"], r["field"], str(r["value"])[:40], r["url"][:70], r["reason"]) for r in rejected],
                        ["Target", "Field", "Value", "URL", "Reason"]), ""]
    if pending:
        lines += ["## Waiting for human confirmation", "",
                  table([(r["target"], r["field"], str(r["value"])[:40], r["url"][:70]) for r in pending],
                        ["Target", "Field", "Value", "URL"]), ""]
    text = "\n".join(lines)
    OUT.write_text(text, encoding="utf-8")
    return text
