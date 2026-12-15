"""Command-line entry point: `python -m tracker <command>`.

  build    - rebuild projects from the datasets and accepted research facts, then write the site JSON
  propose  - run proposed changes through the verification gate (only accepted changes are stored)
  review   - human-only: confirm or reject queued facts from publishers that bar automated access
  qa       - write the data QA report (review/qa_report.md)
  fetch    - read a web page under the source rules (the only way research agents read pages)
  records  - list existing records, to attach facts to them instead of creating duplicates
  backtest - score known stopped projects using only what was true before each decision
  daily    - the daily update: refresh sources, find signals, rebuild, write the digest
  worklist - what the research run should look at: possible stops, open signals, stale records
  resolve  - close signals after reading their documents (clears the "Possible stop" flag they raised)
  terms    - record a publisher's terms-of-use check (lets `fetch` read it; the gate needs the allowlist)
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path


def _build(args) -> int:
    from tracker import build, research
    r = build.run(overlay=research.overlay, baseline=args.baseline, correction=args.correction)
    print(json.dumps({k: v for k, v in r.items() if k not in ("notes", "changes")}, indent=1, default=str))
    for n in r["notes"]:
        print("note:", n)
    return 0


def _propose(args) -> int:
    from tracker import research
    from tracker.verify import gate
    doc = json.loads(Path(args.changes).read_text(encoding="utf-8"))
    changes = research.changes_from_research(doc) if "projects" in doc else research.changes_from_file(doc)
    if args.verify_only or args.no_fetch:
        # Research preview: nothing is stored. Terms findings from this run count as if allowlisted, and
        # --verify-only checks excerpts against the text `fetch` read (fetching under the same rules if needed).
        from tracker import lookup

        def text_fn(url):
            t = lookup.cached_text(url)
            if t is None:
                ok, head, t = lookup.fetch(url)
                if not ok:
                    raise PermissionError(head) if "REFUSED" in head else RuntimeError(head)
            return t
        verdicts = gate.verify(changes, fetch=args.verify_only, prior=research.prior_verdicts(),
                               classify_fn=lookup.preview_classify, text_fn=text_fn if args.verify_only else None)
        fails = 0
        for vd in verdicts:
            if vd.ok:
                mark = "PASS"
            elif vd.reason == "fetch disabled":
                mark = "FORMAT-OK"
            elif vd.pending_human or (vd.reason or "").startswith("not fetched"):
                mark = "HUMAN"
            else:
                mark, fails = "FAIL", fails + 1
            print(f"{mark:9} {vd.change.target} {vd.change.field}={str(vd.change.value)[:40]!r} [{vd.domain}] "
                  f"{'' if mark in ('PASS', 'FORMAT-OK') else vd.reason or ''}")
        for line in research.preview_locations(changes, network=args.verify_only):
            print(line)
        print(json.dumps({"mode": "verify-only" if args.verify_only else "dry-run", "changes": len(verdicts),
                          "failures": fails, "human_review": sum(1 for v in verdicts if v.pending_human)}))
        return 0
    verdicts = gate.verify(changes, fetch=True, prior=research.prior_verdicts())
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
                         pub_date=(gate.parse_date_value(item["pub_date"])[0] if item.get("pub_date") else None),
                         pub_date_precision=(gate.parse_date_value(item["pub_date"])[1] if item.get("pub_date") else "day"),
                         excerpt=item["evidence_excerpt"],
                         notes=item.get("notes") or "", expected=bool(item.get("expected")),
                         fact_date=research._date(item.get("fact_date")), date_excerpt=item.get("date_excerpt") or "")
        vd = gate.Verdict(change=ch, ok=ans == "y", tier=item.get("tier"), domain=gate.host_of(item["url"]),
                          reason=None if ans == "y" else "rejected by human reviewer",
                          notes=["confirmed by human reviewer"] if ans == "y" else [])
        research.record_verdicts([vd], applied_by="human")
    return 0


def _fetch(args) -> int:
    from tracker import lookup
    ok, head, text = lookup.fetch(args.url, terms=args.terms)
    print(head)
    if not ok:
        return 2
    if args.links is not None:
        import re as _re
        links = [ln for ln in lookup.cached_links(args.url)
                 if not args.links or _re.search(args.links, ln[0] + " " + ln[1], _re.I)]
        print(f"{len(links)} link(s)" + (f" matching /{args.links}/" if args.links else ""))
        for t, h in links[:300]:
            print(f"- {t or '(no text)'} -> {h}")
    elif args.grep:
        hits = lookup.grep(text, args.grep)
        print(f"{len(hits)} match(es) for /{args.grep}/ in {len(text)} characters")
        for h in hits:
            print("\n> " + h)
    else:
        print(f"{len(text)} characters; showing {args.offset}-{min(len(text), args.offset + args.max_chars)}")
        print(text[args.offset:args.offset + args.max_chars])
    return 0


def _records(args) -> int:
    from tracker import lookup
    near = tuple(float(x) for x in args.near.split(",")) if args.near else None
    rows = lookup.records(args.state, set(args.status.split(",")) if args.status else None, args.query, near)
    for p in rows:
        who = p.get("developer") or p.get("operator") or p.get("owner") or ""
        where = ", ".join(x for x in (p.get("municipality"), p.get("county")) if x)
        ds = ",".join(sorted({k.split(":")[0] for k in p.get("dataset_keys", [])}))
        extra = []
        if p.get("mw_facility") or p.get("mw_it"):
            extra.append(f"{p.get('mw_facility') or p.get('mw_it'):g} MW")
        if p.get("cost_disclosed_usd"):
            extra.append(f"${p['cost_disclosed_usd'] / 1e9:g}B")
        print(f"{p['id']}\t{p['status']}\t{p.get('name') or '(unnamed)'}\t{who}\t{where}\t"
              f"{p['lat']:.4f},{p['lon']:.4f} {p['location_precision']}\t{ds}\t{' '.join(extra)}")
    print(f"{len(rows)} record(s)")
    if args.held:
        print("Held back from the map (no usable location, any state):")
        for h in lookup.held_back():
            print("held back:", h)
    return 0


def _terms(args) -> int:
    from tracker import lookup
    try:
        f = lookup.record_terms(args.domain, args.publisher, args.tier, args.kind, args.access, args.terms_url,
                                args.evidence)
    except ValueError as ex:
        print(f"REFUSED: {ex}")
        return 2
    print(json.dumps(f, indent=1, ensure_ascii=False))
    return 0


def _qa(args) -> int:
    from tracker import qa
    qa.run()
    print(f"wrote {qa.OUT}")
    return 0


def _daily(args) -> int:
    from tracker import daily
    unknown = set(args.skip) - set(daily.STEPS)
    if unknown:
        print(f"unknown steps: {sorted(unknown)}; choose from {list(daily.STEPS)}")
        return 2
    rep = daily.run(osm_max=args.osm_max, skip=set(args.skip))
    print((daily.OUT / "digest.md").read_text(encoding="utf-8"))
    return 0 if rep["ok"] else 1


def _worklist(args) -> int:
    from tracker import daily
    print(daily.worklist(limit=args.limit))
    return 0


def _resolve(args) -> int:
    from tracker.signals import store
    signals = store.load()
    done = store.resolve(signals, args.ids, args.outcome, args.note)
    for i in args.ids:
        print(f"{i}: {'closed' if i in done else 'not found, or already closed'}")
    if done:
        store.save(signals)
        print("Run `python -m tracker build` to update the site data and flags.")
    return 0 if len(done) == len(args.ids) else 2


def _backtest(args) -> int:
    from tracker.risk import backtest
    cases = backtest.run()
    backtest.write(cases)
    print(backtest.tables(cases))
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m tracker")
    sub = parser.add_subparsers(dest="command", required=True)

    b = sub.add_parser("build", help="Rebuild projects and the site JSON.")
    b.add_argument("--correction", action="store_true",
                   help="after fixing how a source is read: mark this build's changes as corrections in the change log")
    b.add_argument("--baseline", action="store_true", help="First bulk load of a dataset: log no changes.")

    propose = sub.add_parser("propose", help="Submit proposed changes through the verification gate.")
    propose.add_argument("changes", help="Path to a changes JSON file.")
    propose.add_argument("--applied-by", default="research_run", choices=["research_run", "pipeline"])
    propose.add_argument("--no-fetch", action="store_true", help="Dry run: format and value checks only; nothing is fetched or stored.")
    propose.add_argument("--verify-only", action="store_true",
                         help="Research preview: full checks including excerpts on the page (as read by `fetch`); nothing stored.")

    sub.add_parser("review", help="Human review of queued facts from publishers that bar automated access.")

    sub.add_parser("qa", help="Write the data QA report to review/qa_report.md.")

    sub.add_parser("backtest", help="Score the known stopped projects as of the day before each decision.")

    d = sub.add_parser("daily", help="Refresh sources, find signals, rebuild and write the digest.")
    d.add_argument("--osm-max", type=int, default=8, help="OpenStreetMap states to refresh at most (default 8; 51 for a full load).")
    d.add_argument("--skip", nargs="*", default=[], help="Steps to leave out: epoch census pnnl osm gdelt rss watchlist")

    w = sub.add_parser("worklist", help="List what the research run should look at, most important first.")
    w.add_argument("--limit", type=int, default=25, help="Rows per section.")

    rs = sub.add_parser("resolve", help="Close signals after reading their documents.")
    rs.add_argument("ids", nargs="+", help="Signal ids (sig-...).")
    rs.add_argument("--outcome", required=True, choices=["applied", "no_change", "not_relevant", "duplicate"])
    rs.add_argument("--note", required=True, help="What the document said, in one line.")

    f = sub.add_parser("fetch", help="Read a web page under the source rules (allowlist, terms, robots.txt).")
    f.add_argument("url")
    f.add_argument("--terms", action="store_true", help="Allow reading the terms/legal page of an unchecked domain.")
    f.add_argument("--grep", help="Show only passages matching this regular expression.")
    f.add_argument("--links", nargs="?", const="", help="List the page's links (optionally only those matching a regex).")
    f.add_argument("--offset", type=int, default=0)
    f.add_argument("--max-chars", type=int, default=15000)

    t = sub.add_parser("terms", help="Record a publisher's terms-of-use check (review/terms/<domain>.json).")
    t.add_argument("domain")
    t.add_argument("--publisher", required=True)
    t.add_argument("--tier", type=int, required=True, choices=[1, 3])
    t.add_argument("--kind", required=True, choices=["government", "company", "utility", "grid_operator", "court", "news"])
    t.add_argument("--access", required=True, choices=["allowed", "barred", "unknown"])
    t.add_argument("--terms-url")
    t.add_argument("--evidence", required=True, help="What the terms say about robots/automated access/AI and use (quote under 30 words or summarize).")

    r = sub.add_parser("records", help="List existing records (to target their ids instead of creating duplicates).")
    r.add_argument("--state", help="USPS code, e.g. TX")
    r.add_argument("--status", help="Comma-separated: operating,under_construction,planned,stopped")
    r.add_argument("--query", help="Words that must all appear in name, companies, town, county or address")
    r.add_argument("--near", help="lat,lon,km")
    r.add_argument("--held", action="store_true", help="Also list records held back from the map.")

    args = parser.parse_args(argv)
    return {"build": _build, "propose": _propose, "review": _review, "qa": _qa, "fetch": _fetch,
            "records": _records, "terms": _terms, "backtest": _backtest, "daily": _daily, "worklist": _worklist,
            "resolve": _resolve}[args.command](args)


if __name__ == "__main__":
    raise SystemExit(main())
