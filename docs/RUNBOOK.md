# Runbook

Section still to come: the daily automated run and recovery (Phase 4).

## Pipeline (Python)

Set up once: `python -m venv .venv`, then `.venv\Scripts\pip install -e .` (Windows) or `.venv/bin/pip install -e .`.

| Task | Command |
|---|---|
| Rebuild records and the site data | `python -m tracker build` (add `--baseline` for the first bulk load of a new dataset, so it isn't logged as news) |
| Check the data | `python -m pytest tests` and `python -m tracker qa` (writes `review/qa_report.md`) |
| Refresh OpenStreetMap | `python -m tracker.ingest.osm_geofabrik` (all states, priority order, skips unchanged extracts) or name states: `... texas virginia` |
| Submit researched facts | `python -m tracker propose FILE.json` (use `--no-fetch` for a dry run that stores nothing) |
| Rerun the risk backtest | `python -m tracker backtest` (writes `data/master/backtest.json` and the tables in `docs/BACKTEST.md`) |
| Confirm queued facts | `python -m tracker review` (a person opens each URL, checks the excerpt, answers y/n) |
| Read a page under the source rules | `python -m tracker fetch URL [--grep REGEX]` (research runs read pages only this way) |
| Find existing records | `python -m tracker records --state TX --status planned,under_construction [--query words] [--near lat,lon,km]` |
| Record a publisher's terms check | `python -m tracker terms DOMAIN --publisher ... --tier 1|3 --kind ... --access ... --evidence ...` |

**Terms findings.** A research run's terms checks are written to `review/terms/<domain>.json`. `fetch` honors them so research can proceed, but the gate does not. Review each finding (its evidence and robots.txt result), then copy accepted ones into `config/sources_allowlist.yaml` with the evidence in `notes`, and into `docs/SOURCES.md`. Only then do facts from that publisher pass the gate.

**Proposal format.** `{"changes": [{"target": "dc-xxxxxxxxxx" or "new:<key>", "field", "value", "url", "publisher", "title", "pub_date", "evidence_excerpt", "notes"}]}`. The excerpt must be verbatim, under 30 words, and contain every number and date in the value.

**Rejected proposals** are in `review/rejected.json` with the gate's reason. Fix the proposal (usually the excerpt or the value format) and propose again. Never edit `data/master/research_facts.jsonl` by hand.

**Review flags** (`possible_duplicate`, `split_from`, `missing_from_latest_sources`) are listed in the QA report. Records are never merged or deleted automatically.

## State policies and local restrictions

- Add or change one through `propose`, with a `policy:<ST>:<slug>` or `local:<ST>:<slug>` target (fields in `AGENT_UPDATE.md`, section 5). Never edit `data/master/policies.jsonl`: the build writes it.
- When a pause ends or an order replaces a pledge, propose an `end_date` for the old one and a new target for the order. Do not reuse the old target.
- When a research run searches a state and finds no statewide action, add the state and date to `reviewed_none_found` in `config/state_policy.json`.
- Pages to watch for orders go in `config/watchlist.yaml`, after checking robots.txt and terms.

## Tune the risk weights

1. Change the weight in `config/risk_config.yaml` and raise `version`.
2. Run `python -m tracker backtest`, then `python -m tracker build` and `python -m pytest tests`.
3. Write the reason and the before-and-after scores in `docs/BACKTEST.md`. Seven cases are too few to fit weights to, so a change needs a reason beyond a better backtest score.

## Add a source

1. Read the publisher's terms of use and robots.txt, including rules for AI crawlers.
2. Add the domain to `config/sources_allowlist.yaml` under the right tier, with `automated_access` (`allowed`, `barred` or `unknown`) and a note quoting the evidence.
3. Add a line to `docs/SOURCES.md`.

## Refresh the PNNL Atlas

The daily job (Phase 4) flags a new version from the public records API. Download the package by hand from the DOI landing page, put the CSV in `data/sources/pnnl/`, update `VERSION` and `pub_date` in `tracker/ingest/pnnl_atlas.py`, then run `python -m tracker build`. Records missing from the new version are kept and flagged, not deleted.

## Front end

The site is a static Vite + TypeScript app in `web/`. It reads only `data/published/`. Run every command from `web/` after `npm install`.

| Command | What it does |
|---|---|
| `npm run dev` | Copies `data/published/` into `web/public/data/` (gitignored), then starts the dev server. |
| `npm run dev:fixtures` | The same, with fake data from `web/fixtures/`. Run `npm run fixtures` first. Development only. |
| `npm run build` | Type-checks, builds `web/dist/`, and copies `data/published/` into `web/dist/data/`. This is what GitHub Pages serves. |
| `npm run build:snapshot` | Builds one self-contained HTML file with the data inlined: `snapshots/tracker_snapshot_YYYY-MM-DD.html`. The date is the data's as-of date. The file opens offline from `file://`. |
| `npm run check:snapshot` | Opens the newest snapshot from `file://` in Edge with the network blocked, and checks that it renders. |
| `npm run test:ui` | Runs the Playwright tests in `tests/ui/` against `web/dist/`. Screenshots go to `web/test-results/`. Uses the installed Microsoft Edge; set `PW_CHANNEL=chrome` to use Chrome instead. |
| `npm run geo` | Rebuilds `data/published/geo/` from the Census cartographic boundary files (2025, states 1:20m, counties 1:5m). The zips are kept in `data/raw/census/`. Rerun only when Census publishes a new vintage. |

Notes:

- Builds never include `web/public/`, so fixture data cannot reach the site or a snapshot.
- The site loads `data/manifest.json`, then the files it lists. The counties file loads the first time a state is opened. A snapshot carries everything inline as `window.__TRACKER_DATA__`.
- The stats bar is computed in the browser from `projects.json`. For an unfiltered view it must match `states.json` (see `tracker/publish/site.py`). If the two disagree, fix whichever side is wrong; never patch the numbers.
- The palette is set in CSS variables at the top of `web/src/styles.css`. The accent is navy `#364D6E`, and red (`--c-risk`) is used only for risk.
- The footer lists `manifest.attribution`. A new dataset's required attribution goes there, in `tracker/publish/site.py`.
