# Methodology

How the tracker builds its records and numbers. The risk indicator and its backtest are added in Phase 3.

## What a record is

A record is a project or campus: one site with one operator. Building-level mapping data is grouped into campuses (see "Grouping into campuses" below). Every non-empty field on a record links to at least one source with a URL, publisher, publication date and retrieval date. When a value isn't known, the site shows "Not disclosed". Nothing is estimated, inferred or filled from memory.

## Where the records come from

| Layer | What it adds | Status it implies |
|---|---|---|
| PNNL IM3 Open Source Data Center Atlas (ODbL) | Existing facilities mapped in OpenStreetMap, with county | Operating |
| OpenStreetMap via Geofabrik state extracts (ODbL) | Features tagged `telecom=data_center`, `building=data_center`, `industrial=data_centre`, `construction:*` and `proposed:*` variants | Operating, or under construction / planned from the construction and proposed tags |
| Epoch AI, AI data centers (CC BY 4.0) | About 80 large US AI sites with dated timelines, power and an estimated cost | From the dated timeline (below) |
| Research facts | Documents found by the research run, then checked by the verification gate | As the document states |

**Epoch AI status.** If the timeline shows power or buildings in service on or before the run date, the status is operating. If the timeline has entries on or before the run date but nothing in service, it is under construction. If every entry is in the future, it is planned. The construction start date is taken only from a past entry that says construction or land clearing began.

**Owners and users from Epoch AI** are kept only where Epoch marks the attribution `#confident`. `#likely` and `#speculative` attributions are dropped.

## Locations

- **Exact**: an OpenStreetMap area (building or campus outline). The point shown is the centroid.
- **Street**: an OpenStreetMap node, or a street address matched by the US Census Geocoder.
- **Municipality**: the Census Gazetteer internal point of the named town, city or township. **County**: a point inside the named county. Both are approximate and drawn as hollow dots.

Town names repeat within a state (Ohio alone has several Orange and Union townships). The lookup uses the type the source gives ("Orange Township" matches townships only) and the county the source names. A bare name matches the one incorporated city or village of that name if there is exactly one. If more than one place is still possible, the record is placed at the county instead, or held back if no county is given. We never pick one at random.

Records with identical coordinates are drawn as one numbered marker that opens a list of them. They are not spread out on the map, because that would show places no source gives.

Records whose location can't be determined at least to a municipality are held back from the map and listed in `data/master/held_back.json`. State and county are always taken from the Census 2025 cartographic boundary files at the record's point. The map covers the 50 states and DC; records in territories (for example, two Atlas facilities in Puerto Rico) are held back with that reason.

## Grouping into campuses

1. An Atlas row and an OpenStreetMap feature with the same OpenStreetMap id are the same feature.
2. Features with the same status are grouped when one lies inside a campus outline (plus 100 m), when they share an operator and are within 1 km, or when they are within 75 m and neither names a conflicting operator.
3. Features naming different operators are never grouped, and a campus never spans more than 3 km corner to corner (this stops chains of nearby buildings from merging a whole county).
4. An Epoch AI site joins a nearby group (2 km, or 8 km for an approximate location) whose operator, owner or name matches its owner or name, or the single group within 300 m. Two Epoch AI sites are never grouped.

Record ids (`dc-` plus 10 characters) stay the same from run to run. The pipeline never merges or deletes records on its own:

- If new data would join two existing records, they stay separate and both are flagged as possible duplicates.
- If a record's features disappear from every source (a new Atlas version can drop locations), the record is kept as it was and flagged as missing from the latest sources.
- If a record splits, one part keeps the id and the other is flagged with the id it split from.

A person resolves flags with `python -m tracker review`.

## Counts and totals

- **Existing, Under construction, Planned**: counts of records by status. Stopped records are never in these counts.
- **Disclosed investment**: the sum of disclosed costs over pipeline records (planned plus under construction), in nominal dollars as announced, never adjusted. It is always shown with its coverage, for example "cost disclosed for 12 of 140 pipeline projects".
- **Third-party estimates**: Epoch AI's cost figures are calculated from IT power, so they're stored separately as `cost_estimate_usd`, labeled with the estimator, and added to the total only when the "Add third-party cost estimates" toggle is on. The card then says so.
- **Total MW**: the sum of stated facility power, or IT power where only that is stated, over non-stopped records. It is shown with how many records report MW, and what each figure measures is shown next to it on the record.
- **Stopped in last 12 months**: stopped records whose decision date (denial, withdrawal or cancellation) is within 365 days before the data date.
- **Coverage.** Open data under-counts small and enterprise facilities, so "Existing" is a floor, not a census.

## Verification gate

Every change the research run proposes passes through deterministic code (`tracker/verify/gate.py`) before it can reach the site:

1. The source's domain must be on `config/sources_allowlist.yaml`. Excluded, banned, lead-only and unlisted domains are rejected. The tier comes from the allowlist, not from the proposal.
2. For publishers that allow automated access, the gate fetches the page (or PDF) and confirms the quoted excerpt appears on it.
3. Every number and date in the proposed value must appear in the excerpt. Excerpts must be under 30 words.
   - Status, stage, zoning path and site control must be supported by matching wording in the excerpt (for example "broke ground" for under construction, "denied" or "withdrew" for stopped).
   - A state must be named in the excerpt.
   - Coordinates are never proposed; they come only from geocoding a stated address, town or county.
4. **Dates are kept at the precision the source gives.**
   - A source that says only "2028" or "March 2028" gives a year or a month. The site shows it that way and never adds a day.
   - A date the source gives as planned is marked expected and needs forward-looking wording ("expected", "slated", "will").
   - A future date that is not marked expected is rejected.
5. A "stopped" status, a new cost figure, or a state-policy change needs a Tier 1 source or two independent Tier 2 or 3 sources. Facts accepted in earlier runs count toward this.
6. Publishers whose terms bar automated access, or whose terms haven't been checked, are never fetched. Their facts wait in `review/pending_human.json` until a person confirms them (`python -m tracker review`), unless a fetchable source supports the same value.

Research runs read pages only through `python -m tracker fetch`. It applies the same allowlist and robots.txt rules, including on every redirect, so a page the gate may not fetch is never read during research either. A publisher's terms check made during research lets the run read that publisher. Its facts count only after a person reviews the check and adds the publisher to the allowlist.

Rejected changes and their reasons are kept in `review/rejected.json`. Accepted facts are stored in `data/master/research_facts.jsonl`, and every applied change is recorded in the change log.

## Conflicting sources

All values are kept. The site shows the most authoritative one (research documents over datasets, lower tier number first) with a "sources differ" note listing the others. Between research documents of the same tier, the most recently dated one is shown; a document with no date of its own ranks after dated ones.

For a record's **status** the order is:

1. a verified research document;
2. Epoch AI's dated timeline, for its sites;
3. the most recent dated dataset. The Atlas is built from an earlier OpenStreetMap snapshot, so a current OpenStreetMap tag for the same building (for example `construction=data_center`) is shown over the Atlas's "existing".

When the buildings in one campus carry different statuses in the same source, the site shows the main site's status. A "buildings in this group differ" note lists the others; for example, a running campus with a new building under construction.

## Quotation and copyright

Only metadata and an evidence excerpt of under 30 words are stored for each source. The site shows a quote only when the excerpt is under 15 words. Article text is never republished.

## Risk indicator and backtest

These are added in Phase 3. The risk indicator will be a rule-based score from 0 to 100, not a probability, with weights in [`config/risk_config.yaml`](../config/risk_config.yaml). Every point will cite evidence, and unknown inputs will score 0 and lower `data_completeness`.
