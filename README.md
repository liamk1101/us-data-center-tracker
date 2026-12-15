# US Data Center Tracker

A web dashboard that tracks US data centers, existing and in the pipeline. It updates once a day and flags pipeline projects at risk of being stopped, blocked or delayed. Every displayed fact links to a dated source document. No paid data and no API keys.

**Site:** https://liamk1101.github.io/us-data-center-tracker/ · **Offline copy:** the `snapshot` release · **Daily log:** the "Daily digest" issue

**How it updates:** a GitHub Action refreshes the datasets every morning and collects unverified news and government-page signals. A separate research run reads the documents behind them and submits sourced changes through a verification gate. Researched pipeline coverage so far: TX, VA, GA, OH, AZ, PA.

## Layout

```
tracker/          Python package (the pipeline): ingest/, signals/, resolve/, verify/, risk/, publish/, cli.py
config/           sources_allowlist.yaml, news_outlets.yaml, watchlist.yaml, risk_config.yaml, state_policy.json, contact.yaml
.github/          daily.yml (the daily update), pages.yml (checks, then deploys), ci.yml (checks on branches)
data/             master store and published/ JSON for the site
review/           rejected.json (gate rejections), pending_human.json (facts awaiting a person), qa_report.md
web/              Vite + TypeScript + D3 front end
docs/             SOURCES.md, METHODOLOGY.md, DATA_DICTIONARY.md, RUNBOOK.md
tests/            pytest (pipeline/) and Playwright (ui/)
AGENT_UPDATE.md   standing instructions for the daily verified research run
DATA_LICENSE      ODbL notice for the published data
```

## Running it

Python 3.12 (`pip install -r requirements.txt` in a virtual environment), Node 22 for the site.

```
python -m tracker build             # datasets + verified research facts -> data/master and data/published
python -m tracker propose FILE      # run proposed changes through the verification gate
python -m tracker daily             # the daily update: refresh sources, find signals, rebuild, write the digest
python -m tracker worklist          # what the research run should look at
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
