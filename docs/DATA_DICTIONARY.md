# Data dictionary

The pipeline writes the site's data to `data/published/`. The web app loads `data/manifest.json` at runtime and fetches the other files it lists, so a daily data update needs no rebuild. The single-file snapshot inlines the same files.

Python models: [`tracker/models.py`](../tracker/models.py). Two rules apply to every record:

- Every non-null fact field has at least one source id in `field_sources`.
- Unknown values are `null` and display as **"Not disclosed"**. Nothing is estimated or filled from memory.

## `manifest.json`

| Key | Type | Meaning |
|---|---|---|
| `schema_version` | int | Bumped on breaking changes to these files. |
| `generated_at` | ISO datetime | Same as `data_as_of`. |
| `data_as_of` | ISO datetime | Last time any published data changed (shown in the header). |
| `last_checked` | ISO datetime | Last run, even if nothing changed (shown in the header). |
| `files` | object | Relative paths: `projects`, `sources`, `states`, `changes`, `signals`, `policies`, `geo_states`, `geo_counties`. |
| `context` | object | National context chips, e.g. `census_c30` `{value_musd_saar, month, preliminary, source_id}` or `null`. |
| `attribution` | list of `{text, url}` | Footer attributions (ODbL, CC BY, GDELT). |

## `projects.json`

`{"projects": [Project, ...]}`. One entry per project/campus.

| Field | Type | Notes |
|---|---|---|
| `id` | string | Stable id, `dc-` + 10 chars. |
| `name`, `aliases[]` | string, list | As stated by a source. |
| `developer`, `operator`, `owner` | string | |
| `end_user` | string | Only if disclosed. `end_user_disclosed` is true/false/null. |
| `lat`, `lon` | number | WGS84. |
| `location_precision` | enum | `exact` · `parcel` · `street` · `municipality` · `county`. `street` with `location_approximate: true` means a point on the named road (the source gives a road or intersection but no street number). |
| `location_approximate` | bool | True when precision is `municipality` or `county`: draw a **hollow** dot. |
| `address`, `municipality`, `county`, `state`, `county_fips` | string | `state` is the USPS code (e.g. `TX`). |
| `status` | enum | `operating` · `under_construction` · `planned` · `stopped`. |
| `status_detail` | string | Free text, e.g. "denied, under appeal". |
| `stage` | enum | `announced` · `application_filed` · `approved` · `permits_issued` · `site_work` · `vertical` · `energized`. |
| `status_as_of` | date | |
| `decision_date` | date | For stopped projects: date of the denial, withdrawal or cancellation. `decision_date_precision` as above; `cost_announced_date` has `cost_announced_date_precision` too. |
| `cost_disclosed_usd` | number | Announced by a developer, company or government. Counted in "$ disclosed". |
| `cost_basis` | string | Whole campus vs. phase, IT equipment in or out, year announced. |
| `cost_announced_date` | date | |
| `cost_estimate_usd`, `cost_estimate_by` | number, string | Third-party estimate (e.g. Epoch AI). **Never** added to "$ disclosed" unless the user turns on the labeled toggle. |
| `mw_it`, `mw_facility`, `mw_basis` | number, number, string | `mw_basis` says what the figure is (e.g. "Epoch AI estimate of current facility power"). |
| `sq_ft`, `acres`, `buildings` | number | |
| `announced_date`, `application_date`, `approval_date`, `construction_start_date`, `construction_end_date` | date | Each has a matching `*_is_expected` bool (true = forecast, false = actual) and `*_precision` (`day`, `month` or `year`). A month or year is stored as the first day of the period and shown without a day. |
| `zoning_path` | enum | `by_right` · `rezoning` · `conditional_use` · `annexation` · `unknown`. |
| `permits[]` | list | `{type, agency, status, date, source_id}`. |
| `utility`, `iso_rto`, `interconnection_status`, `energization_status`, `site_control` | string / enum | `site_control`: `owned` · `under_contract` · `none` (a source says the land is not bought or under contract) · `unknown`. |
| `local_moratorium_ids[]` | list | Ids in `policies.json`. |
| `opposition_groups[]`, `litigation[]`, `officials_opposed` | | `litigation` items: `{description, status, date, source_id}`. |
| `risk_score`, `risk_tier`, `risk_components[]`, `data_completeness` | | Planned and under-construction projects only; missing otherwise. Tier: `low` · `elevated` · `high` · `critical`. Components: `{factor, group, points, evidence_source_ids, note}`; their points add up to the score. Rules: METHODOLOGY. |
| `risk_unknown_inputs[]` | list | Scoring inputs no source states. `data_completeness` = 1 − (length ÷ 10). |
| `power_status` | enum | `energized` · `secured` · `in_queue` · `not_secured` · `paused` |
| `energization_date` | date | With `_is_expected` and `_precision`, like the other dates. |
| `prior_denial` | text | An earlier denial or withdrawal at this site, or of this developer in this jurisdiction. |
| `signals[]`, `possible_stop` | | `signals`: ids in `signals.json` of open signals matched at 0.60 or more; they put the news badge on the map. `possible_stop`: shows the "Possible stop: unverified" flag. Rules: METHODOLOGY. |
| `field_sources` | object | `{field_name: [source_id, ...]}` for every non-null fact. Drives the superscript links. |
| `sources[]` | list | All source ids this record cites. |
| `source_locators` | object | `{source_id: url}` element-level link that overrides the source's URL for this record (e.g. the OSM way page for a dataset source). |
| `conflicts[]` | list | `{field, values: [{value, source_id}], displayed_source_id, note}`: show "sources differ". |
| `dataset_keys[]` | list | Dataset element keys merged into this record (e.g. `osm:way/123`, `pnnl:way/123`, `epoch:Colossus 2`). |
| `review_flags[]` | list | e.g. `possible_duplicate:dc-…`, `needs_human_confirmation`. |
| `last_verified` | timestamp (UTC) | When a research run last accepted a fact for this record. The site shows it as a date in the viewer's time zone. |

## `sources.json`

`{"sources": {id: Source}}`. `Source = {id, url, publisher, title, pub_date, retrieved_at, tier (1-3), license, evidence_excerpt, kind}`. `kind` is `dataset`, `document` or `geocoder`. `evidence_excerpt` is verbatim and appears in this file only when it is 14 words or fewer, so the site can show it as a quote; longer excerpts (up to 29 words) stay in the master store for verification and are never published.

## `states.json`

`{"states": {USPS: StateSummary}}`, also `"US"` for the national totals. `StateSummary` = `{name, fips, counts: {operating, under_construction, planned, stopped, stopped_last_12m}, cost_disclosed_usd, cost_disclosed_count, pipeline_count, mw_total, mw_count, high_or_critical, policy: StatePolicy|null, active_local_moratoria}`. The site recomputes the stats bar from `projects.json` when filters change; these totals are the unfiltered values, and the tests check they match the records.

## `changes.json`, `signals.json`, `policies.json`

- `changes.json`: `{"changes": [ChangeLogEntry]}` with `{date, project_id, field, old, new, source_id, applied_by}`; `applied_by` is `pipeline`, `research_run` or `human`. `correction: true` marks a change made because the tracker had read the source wrongly: nothing changed at the site itself. `(record)` with `new: "removed"` is a record a person ruled out (`config/map_exclusions.yaml`); `old` is its name.
- `signals.json`: `{"signals": [Signal]}`: `{id, url, outlet, date, headline, keyword_class, kind, state, place, matched_project_ids, match_confidence, status}`. `keyword_class`: `stop` · `approval` · `construction` · `policy` · `other`. `kind`: `news` · `government_page`. `status`: `open` · `resolved`. Last 60 days, reviewed outlets and government pages only. Always shown as **unverified**.
- `policies.json`: `{"state_policy": {"states": {USPS: StatePolicy}, "status_values": [...]}, "local": [PolicyAction]}`.
  - `StatePolicy` = `{status, scope, effective_date, end_date, as_of, source_ids, actions: [PolicyAction]}`. `status` is the strongest active action; `none_known` means searched, nothing found; a state that is missing has not been reviewed.
  - `PolicyAction` = `{id, level, state, policy_type, jurisdiction, fips, county_fips, scope, start_date, end_date, duration, exemption[], min_mw, active, active_note, source_ids}`. `active` is worked out from the stated dates on the build date; `active_note` says why when it is false.
  - In `changes.json`, a policy change carries the policy id in `project_id`.

## `geo/`

`states.topo.json` (Census `cb_2025_us_state_20m`, object `states`, feature id = state FIPS) and `counties.topo.json` (Census `cb_2025_us_county_5m`, object `counties`, feature id = 5-digit county FIPS). Public domain.

## Working files in `data/master/` (not published on the site)

- `signals.jsonl`: every signal, including unreviewed outlets, with `found_by` (`gdelt` · `rss` · `watchlist`), `match_rule`, `first_seen`, `resolution` (`applied` · `no_change` · `not_relevant` · `duplicate`) and the research run's note. Unmatched leads are dropped after 90 days (30 for unreviewed outlets) and stay in git history.
- `flags.json`: open "Possible stop" flags, the date each was raised and the signals behind it.
- `watch_state.json`: hashes of the links and data center passages last seen on each watched page, and the GDELT files already read.
