# Methodology

*Stub. Written in full in Phase 3 (risk engine and backtest).*

This page will cover:

- **Counts and totals.** How the stats bar counts existing, under-construction and planned projects; why stopped projects are excluded from the main counts; how disclosed cost totals are summed (nominal, never adjusted) and how coverage is reported.
- **Disclosed vs. estimated cost.** Disclosed figures come from developers, companies or governments. Third-party estimates (e.g., Epoch AI, calculated from IT power) are kept in a separate field and are only added to totals through a labeled toggle.
- **Risk indicator.** A transparent, rule-based score from 0 to 100. It is not a probability. Weights live in [`config/risk_config.yaml`](../config/risk_config.yaml). Every point cites evidence; unknown inputs score 0 and lower `data_completeness`.
- **Backtest.** Results for the seed projects, scored only on facts dated before each decision, with any weight changes and their rationale.
- **Known gaps.** Open data under-counts small and enterprise facilities.
