"""Command-line entry point: `python -m tracker <command>`.

  build    - rebuild projects from the datasets and accepted research facts, then write the site JSON
  propose  - run proposed changes through the verification gate (only accepted changes are stored)
  review   - human-only: confirm or reject queued facts from publishers that bar automated access
  qa       - write the data QA report (review/qa_report.md)
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path


def _build(args) -> int:
    from tracker import build, research
    r = build.run(overlay=research.overlay, baseline=args.baseline)
    print(json.dumps({k: v for k, v in r.items() if k != "notes"}, indent=1, default=str))
    for n in r["notes"]:
        print("note:", n)
    return 0


def _propose(args) -> int:
    from tracker import research
    from tracker.verify import gate
    doc = json.loads(Path(args.changes).read_text(encoding="utf-8"))
    changes = research.changes_from_research(doc) if "projects" in doc else research.changes_from_file(doc)
    verdicts = gate.verify(changes, fetch=not args.no_fetch)
    if args.no_fetch:          # dry run: format checks only, nothing is stored
        counts = {"dry_run_format_failures": sum(1 for v in verdicts if v.reason != "fetch disabled" and not v.pending_human)}
    else:
        counts = research.record_verdicts(verdicts, applied_by=args.applied_by)
    for vd in verdicts:
        mark = "OK " if vd.ok else ("HUM" if vd.pending_human else "REJ")
        print(f"{mark} {vd.change.target} {vd.change.field}={str(vd.change.value)[:40]!r} [{vd.domain}] {vd.reason or ''}")
    print(json.dumps(counts))
    return 0


def _review(args) -> int:
    """Interactive. A person reads the source page in a browser and answers y/n/s for each queued fact."""
    from tracker import research
    from tracker.verify import gate
    pending = json.loads(research.PENDING.read_text(encoding="utf-8")) if research.PENDING.exists() else []
    if not pending:
        print("Nothing waiting for review.")
        return 0
    for item in list(pending):
        print("\n" + "-" * 72)
        print(f"{item['target']}  {item['field']} = {item['value']!r}")
        print(f"Source: {item['publisher']}, {item.get('title') or ''} ({item.get('pub_date') or 'no date'})")
        print(f"URL:    {item['url']}")
        print(f"Excerpt: \"{item['evidence_excerpt']}\"")
        print(f"Why queued: {item.get('reason') or 'needs human confirmation'}")
        ans = input("Open the URL yourself. Is the excerpt on the page and does it support the value? [y/n/s=skip] ").strip().lower()
        if ans not in ("y", "n"):
            continue
        ch = gate.Change(id=item["id"], target=item["target"], field=item["field"], value=item["value"], url=item["url"],
                         publisher=item["publisher"], title=item.get("title") or "",
                         pub_date=research._date(item.get("pub_date")), excerpt=item["evidence_excerpt"],
                         notes=item.get("notes") or "")
        vd = gate.Verdict(change=ch, ok=ans == "y", tier=item.get("tier"), domain=gate.host_of(item["url"]),
                          reason=None if ans == "y" else "rejected by human reviewer",
                          notes=["confirmed by human reviewer"] if ans == "y" else [])
        research.record_verdicts([vd], applied_by="human")
    return 0


def _qa(args) -> int:
    from tracker import qa
    qa.run()
    print(f"wrote {qa.OUT}")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m tracker")
    sub = parser.add_subparsers(dest="command", required=True)

    b = sub.add_parser("build", help="Rebuild projects and the site JSON.")
    b.add_argument("--baseline", action="store_true", help="First bulk load of a dataset: log no changes.")

    propose = sub.add_parser("propose", help="Submit proposed changes through the verification gate.")
    propose.add_argument("changes", help="Path to a changes JSON file.")
    propose.add_argument("--applied-by", default="research_run", choices=["research_run", "pipeline"])
    propose.add_argument("--no-fetch", action="store_true", help="Dry run: format checks only; nothing is fetched or stored.")

    sub.add_parser("review", help="Human review of queued facts from publishers that bar automated access.")

    sub.add_parser("qa", help="Write the data QA report to review/qa_report.md.")

    args = parser.parse_args(argv)
    return {"build": _build, "propose": _propose, "review": _review, "qa": _qa}[args.command](args)


if __name__ == "__main__":
    raise SystemExit(main())
