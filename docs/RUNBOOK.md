# Runbook

## Pipeline (Python)

Set up once: `python -m venv .venv`, then `.venv\Scripts\pip install -r requirements.txt` (Windows) or `.venv/bin/pip install -r requirements.txt`. The versions there are the ones GitHub uses.

| Task | Command |
|---|---|
| Rebuild records and the site data | `python -m tracker build` (add `--baseline` for the first bulk load of a new dataset, so it isn't logged as news; add `--correction` after fixing how a source is read, so the change log says so) |
| Check the data | `python -m pytest tests` and `python -m tracker qa` (writes `review/qa_report.md`) |
| Refresh OpenStreetMap | `python -m tracker.ingest.osm_geofabrik` (all states, priority order, skips unchanged extracts) or name states: `... texas virginia` |
| Submit researched facts | `python -m tracker propose FILE.json` (use `--no-fetch` for a dry run that stores nothing) |
| Rerun the risk backtest | `python -m tracker backtest` (writes `data/master/backtest.json` and the tables in `docs/BACKTEST.md`) |
| Confirm queued facts | `python -m tracker review` (a person opens each URL, checks the excerpt, answers y/n) |
| Read a page under the source rules | `python -m tracker fetch URL [--grep REGEX]` (research runs read pages only this way) |
| Find existing records | `python -m tracker records --state TX --status planned,under_construction [--query words] [--near lat,lon,km]` |
| Run the daily update by hand | `python -m tracker daily` (add `--skip osm` to leave out the large map downloads). The digest is written to `data/raw/daily/digest.md`; nothing is committed or posted. |
| List what needs research | `python -m tracker worklist` |
| Close a signal | `python -m tracker resolve sig-... --outcome applied\|no_change\|not_relevant\|duplicate --note "..."` |
| Record a publisher's terms check | `python -m tracker terms DOMAIN --publisher ... --tier 1|3 --kind ... --access ... --evidence ...` |

**Terms findings.** A research run's terms checks are written to `review/terms/<domain>.json`. `fetch` honors them so research can proceed, but the gate does not. Review each finding (its evidence and robots.txt result), then copy accepted ones into `config/sources_allowlist.yaml` with the evidence in `notes`, and into `docs/SOURCES.md`. Only then do facts from that publisher pass the gate.

**Proposal format.** `{"changes": [{"target": "dc-xxxxxxxxxx" or "new:<key>", "field", "value", "url", "publisher", "title", "pub_date", "evidence_excerpt", "notes"}]}`. The excerpt must be verbatim, under 30 words, and contain every number and date in the value.

**Rejected proposals** are in `review/rejected.json` with the gate's reason. Fix the proposal (usually the excerpt or the value format) and propose again. Never edit `data/master/research_facts.jsonl` by hand.

**Review flags** (`possible_duplicate`, `split_from`, `missing_from_latest_sources`) are listed in the QA report. Records are never merged or deleted automatically.

**Map entries that are not data centers.** Anyone can tag anything on OpenStreetMap, so now and then an office or a shop arrives as a data center. Add its element to `config/map_exclusions.yaml` with the reason and run `python -m tracker build`. Only a person does this. Correcting the tag on openstreetmap.org fixes it for everyone.

## The daily run

`.github/workflows/daily.yml` runs at 11:17 UTC (6:17 AM Eastern in winter, 7:17 AM in summer). GitHub can start it up to an hour late. Start it by hand under **Actions > Daily update > Run workflow**, or with `gh workflow run daily.yml`.

1. **Refresh the datasets.** Epoch AI, Census C30 and the PNNL version are checked daily. OpenStreetMap is refreshed for up to 8 states a day, the longest-waiting first, so every state is refreshed about weekly. To load every state at once, run the workflow with `osm_max` set to 51.
2. **Find signals** (docs/METHODOLOGY.md, "Signals").
3. **Rebuild**, then run the tests, the QA report, the site build, the browser tests and the offline-snapshot test.
   The first load of a state's map data adds records in bulk. The digest counts and names them, but they are not logged as daily changes.
4. **If everything passes:** commit the data, deploy the site, replace the offline file on the `snapshot` release, and post the digest on the issue labeled `daily-digest`. Running it twice in a day replaces that day's comment.
5. **If anything fails:** nothing is committed or published, and an issue labeled `pipeline-failure` is opened. The next successful run closes it.

One failing source does not stop the run. It is listed in the digest under "Failures", and its last good data stays in use. GDELT looks back 48 hours, so one missed day loses nothing.

Pushes to `main` run the same checks in `pages.yml` before the site is deployed. Other branches and pull requests run them in `ci.yml`.

### Recover from a failed run

1. Open the run linked in the `pipeline-failure` issue and find the red step.
2. Match it:

| Step | Usual cause | What to do |
|---|---|---|
| Update the data | The rebuild raised an error; the digest in the issue shows it under "rebuild" | Reproduce with `python -m tracker daily --skip osm`, fix, push |
| Pipeline and data tests | New source data broke a rule, such as a point outside its state | Run `python -m pytest` after a local `daily`. Fix the ingest rule or hold the record back; never relax the test to get it through |
| Data QA report | A field without a source | Find the field in `review/qa_report.md` |
| Browser tests | A site change or an unusual value | `npm run build`, then `npm run test:ui` |
| Commit the data | Someone pushed during the run | Run the workflow again |
| Deploy | A GitHub Pages problem | Run **Deploy site** again |

3. Run the workflow again. The failed run saved nothing, so it starts from the last good data.

To undo a bad update that did get published, run `git revert <commit>` and push. The site redeploys from the reverted data.

GitHub turns off scheduled workflows after 60 days without a commit. The daily commit prevents that. If it happens anyway, re-enable the workflow under **Actions**.

## Run the research procedure by hand

Open Claude Code in the repo folder and say: "Follow AGENT_UPDATE.md section 7." It works through `python -m tracker worklist`, submits sourced changes through the gate, runs the tests, pushes, and comments on the digest issue. To do it yourself, follow the same steps.

## Add a watchlist page

1. Choose a page that links directly to the documents (an agenda list, a press-release list, a bill's history).
2. Check it: `python -m tracker fetch URL --links "agenda|minutes"`. It must list the documents. A page that loads them with JavaScript shows none and cannot be watched.
3. The site must be Tier 1 with `automated_access: allowed`. If it is not listed, check its terms first ("Add a source").
4. Add it to `pages` in `config/watchlist.yaml`. `kind: local_agendas`, with the `municipality` or `county`, links what it finds to the tracked projects there.
5. The first run records the page as it is; signals start with the next change.

Some pages cover one year only (Fairfax County minutes, Pennsylvania press releases, Lake County, Indiana agendas). Replace their addresses each January.

To let another news outlet's headlines appear, add it to `config/news_outlets.yaml` under the rules at the top of that file. The digest lists the outlets seen that nobody has reviewed.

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

The daily job flags a new version from the public records API. Download the package by hand from the DOI landing page, put the CSV in `data/sources/pnnl/`, update `VERSION` and `pub_date` in `tracker/ingest/pnnl_atlas.py`, then run `python -m tracker build`. Records missing from the new version are kept and flagged, not deleted.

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
