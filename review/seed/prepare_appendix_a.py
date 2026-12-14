"""Turn the Appendix A research file into gate proposals (review/seed/appendix_a_proposals.json).

Every adjustment keeps only what the excerpt states; each one is listed here so it can be reviewed:
- officials_opposed is a yes/no field: a fact describing an official vote or statement against the
  project becomes `true` (the description moves to notes). A township leaving LEAP is not opposition
  to the project as stated, so that fact is dropped.
- "No end user identified" / "end user not disclosed" are not values: dropped (the site shows
  "Not disclosed").
- The Wildcat Ridge `permits` fact describes the application, not a permit with agency and status:
  dropped (the denial is carried by status and status_detail).
- Delhi: Bridge's "423-acre site just west of US Highway 127" is not an address: dropped. The LEAP
  address loses its parenthetical.
- Archbald: "Archbald (Borough)" -> "Archbald", so both sources agree and the town can be located.
- Wildcat Ridge: the council vote (Oct 21) is the decision date; the written decision (Oct 22) is
  dropped as a second decision_date.
- Delhi owner: parenthetical dropped from the value (it stays in notes).
- Cost basis added where the excerpt states it.
Local policies in the research file are kept for Phase 3 (state and local policy).

Run: python review/seed/prepare_appendix_a.py
"""

from __future__ import annotations

import json
import re
from pathlib import Path

# Notes never mention the internal request list (the brief is internal): such sentences are dropped.
_INTERNAL = re.compile(r"requester|the brief|\bbrief\b|\bseed\b|appendix|user's list|requested", re.I)


def scrub(text: str) -> str:
    parts = re.split(r"(?<=[.;])\s+", text or "")
    return " ".join(p for p in parts if not _INTERNAL.search(p)).strip()

HERE = Path(__file__).parent
SRC = HERE / "appendix_a_research.json"
OUT = HERE / "appendix_a_proposals.json"


def main() -> None:
    doc = json.loads(SRC.read_text(encoding="utf-8"))
    changes, dropped = [], []
    for proj in doc["projects"]:
        key = proj["key"]
        for f in proj["facts"]:
            field, value, url = f["field"], f.get("value"), f["url"]
            notes = scrub(f.get("notes") or "")
            if field == "end_user":
                dropped.append((key, field, value, "not a value"))
                continue
            if field == "permits":
                dropped.append((key, field, value, "no agency or status stated"))
                continue
            if field == "officials_opposed":
                if "michiganpublic.org" in url:
                    dropped.append((key, field, value, "ending LEAP membership is not stated opposition"))
                    continue
                notes = f"{value}. {notes}".strip()
                value = True
            if key == "delhi-township-mi" and field == "address":
                if "bridgemi.com" in url:
                    dropped.append((key, field, value, "not an address"))
                    continue
                value = "College Road, Delhi Township"
            if key == "delhi-township-mi" and field == "owner":
                notes = f"{value}. {notes}".strip()
                value = "Holding company associated with the rental housing developer DTN Management"
            if key == "wildcat-ridge-pa" and field == "municipality":
                value = "Archbald"
            if key == "wildcat-ridge-pa" and field == "decision_date" and value == "2026-10-22":
                dropped.append((key, field, value, "written decision; the vote date is used"))
                continue
            changes.append({
                "target": f"new:{key}", "field": field, "value": value, "url": url,
                "publisher": f.get("publisher"), "title": f.get("title"), "pub_date": f.get("pub_date"),
                "evidence_excerpt": f["evidence_excerpt"], "notes": notes,
            })
            # Cost basis, from the same excerpt, where it states one.
            if field == "cost_disclosed_usd" and key == "westfield-ma" and "2.5" in f["evidence_excerpt"]:
                changes.append({**changes[-1], "field": "cost_basis",
                                "value": "Applicant: $2.5 - $3 billion build-out over 10 -15 years; upper figure shown"})
            if field == "cost_disclosed_usd" and key == "delhi-township-mi" and "purelansing" in url:
                changes.append({**changes[-1], "field": "cost_basis",
                                "value": "LEAP: $10B data center (whole project, as announced)"})
    OUT.write_text(json.dumps({"changes": changes}, indent=1, ensure_ascii=False), encoding="utf-8")
    print(f"{len(changes)} proposals -> {OUT.name}; dropped {len(dropped)}:")
    for d in dropped:
        print("  ", d)


if __name__ == "__main__":
    main()
