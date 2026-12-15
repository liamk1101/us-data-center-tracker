# US Data Center Tracker

A web dashboard that tracks US data centers, existing and in the pipeline. It updates once a day and flags pipeline projects at risk of being stopped, blocked or delayed. Every displayed fact links to a dated source document. No paid data and no API keys.

**Status:** Phase 3. The core datasets, the front end, pipeline coverage for six states (TX, VA, GA, OH, AZ, PA), the policy layer and the risk indicator are in place. Daily automation and hosting come in Phase 4.

## Layout

```
tracker/          Python package (the pipeline): ingest/, signals/, resolve/, verify/, risk/, publish/, cli.py
config/           sources_allowlist.yaml, risk_config.yaml, watchlist.yaml, state_policy.json, contact.yaml
data/             master store and published/ JSON for the site
review/           rejected.json (gate rejections), pending_human.json (facts awaiting a person), qa_report.md
web/              Vite + TypeScript + D3 front end
docs/             SOURCES.md, METHODOLOGY.md, DATA_DICTIONARY.md, RUNBOOK.md
tests/            pytest (pipeline/) and Playwright (ui/)
AGENT_UPDATE.md   standing instructions for the daily verified research run
DATA_LICENSE      ODbL notice for the published data
```

## Running it

Python 3.12 (`pip install -e .` in a virtual environment), Node 20+ for the site.

```
python -m tracker build             # datasets + verified research facts -> data/master and data/published
python -m tracker propose FILE      # run proposed changes through the verification gate
python -m tracker review            # human only: confirm or reject facts from publishers that bar automated access
python -m tracker backtest          # score known stopped projects as of the day before each decision
python -m tracker qa                # data QA report -> review/qa_report.md
python -m tracker.ingest.osm_geofabrik [state ...]   # refresh OpenStreetMap extracts (one state at a time)
python -m pytest tests              # pipeline and data QA tests

cd web && npm install
npm run dev                         # local site on the published data
npm run build:snapshot              # single-file offline snapshot in snapshots/
npm run test:ui                     # Playwright screenshots
```

How records, counts, the verification gate and the risk indicator work: [docs/METHODOLOGY.md](docs/METHODOLOGY.md). How the risk indicator did on known cases: [docs/BACKTEST.md](docs/BACKTEST.md). Field definitions: [docs/DATA_DICTIONARY.md](docs/DATA_DICTIONARY.md).

## Data and licenses

- Sources, tiers, licenses and access rules: [docs/SOURCES.md](docs/SOURCES.md).
- Published data files are released under the ODbL: see [DATA_LICENSE](DATA_LICENSE).
- Contains information from OpenStreetMap and the PNNL IM3 Open Source Data Center Atlas, available under the ODbL. Includes data from Epoch AI, AI data centers dataset (CC BY 4.0). News discovery by the GDELT Project.

## Internal material

Internal reference documents live outside this repo and are listed in `.gitignore` (`docs/reference/`). Nothing from them is published here.
