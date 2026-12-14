# US Data Center Tracker

A web dashboard that tracks US data centers, existing and in the pipeline. It updates once a day and flags pipeline projects at risk of being stopped, blocked or delayed. Every displayed fact links to a dated source document. No paid data and no API keys.

**Status:** Phase 0 (setup and source audit). Nothing is built yet beyond the repo layout and the source audit.

## Layout

```
tracker/          Python package (the pipeline): ingest/, signals/, resolve/, verify/, risk/, publish/, cli.py
config/           sources_allowlist.yaml, risk_config.yaml, watchlist.yaml, state_policy.json, contact.yaml
data/             master store and published/ JSON for the site
review/           rejected.json (proposals the verification gate turned down)
web/              Vite + TypeScript + D3 front end
docs/             SOURCES.md, METHODOLOGY.md, DATA_DICTIONARY.md, RUNBOOK.md
tests/            pytest (pipeline/) and Playwright (ui/)
AGENT_UPDATE.md   standing instructions for the daily verified research run
DATA_LICENSE      ODbL notice for the published data
```

Run the pipeline as `python -m tracker <command>`.

## Data and licenses

- Sources, tiers, licenses and access rules: [docs/SOURCES.md](docs/SOURCES.md).
- Published data files are released under the ODbL: see [DATA_LICENSE](DATA_LICENSE).
- Contains information from OpenStreetMap and the PNNL IM3 Open Source Data Center Atlas, available under the ODbL. Includes data from Epoch AI, AI data centers dataset (CC BY 4.0). News discovery by the GDELT Project.

## Internal material

Internal reference documents live outside this repo and are listed in `.gitignore` (`docs/reference/`). Nothing from them is published here.
