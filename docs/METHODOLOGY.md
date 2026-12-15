# Methodology

How the tracker builds its records, numbers and risk indicator. The backtest has its own page: [BACKTEST.md](BACKTEST.md).

## What a record is

A record is a project or campus: one site with one operator. Building-level mapping data is grouped into campuses (see "Grouping into campuses" below). Every non-empty field on a record links to at least one source with a URL, publisher, publication date and retrieval date. When a value isn't known, the site shows "Not disclosed". Nothing is estimated, inferred or filled from memory.

## Where the records come from

| Layer | What it adds | Status it implies |
|---|---|---|
| PNNL IM3 Open Source Data Center Atlas (ODbL) | Existing facilities mapped in OpenStreetMap, with county | Operating |
| OpenStreetMap via Geofabrik state extracts (ODbL) | Features tagged `telecom=data_center`, `building=data_center`, `industrial=data_centre`, `construction:*` and `proposed:*` variants | Operating, or under construction / planned from the construction and proposed tags. Also under construction when the land or building itself is marked `construction`, and planned when the name itself starts with "Proposed" |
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

Record ids (`dc-` plus 10 characters) stay the same from run to run. The pipeline never merges or deletes records on its own. A person can rule out a map element that is tagged as a data center but is not one (`config/map_exclusions.yaml`); the change log then shows the record as removed. Otherwise:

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

## State policies and local restrictions

A policy is a record of its own with its own sources: a state action (`policy:TX:...`) or a local ban, moratorium or ballot measure (`local:OH:...`). Policies pass through the same gate as project facts, and a state policy needs a Tier 1 source or two independent ones.

- **Headline.** A state shows its strongest active action, in this order: statewide pause in effect, pause for some projects, pledged pause, conditional moratorium, tax incentive paused or ended, large-load connections paused, rules tightening. Every action on record is listed under it.
- **"No statewide action found"** appears only for states a research run actually searched, with the date. Other states show "not reviewed yet".
- **Pledges** count only when made or held by a sitting governor or governor-elect.
- **Active or not.** A policy stops counting after its stated end. If a source gives only a length ("180 days"), it stops counting when that time has run from the start date, and the site says no extension is on record. With no stated start, the time runs from the day the source was read, which is the latest it can have begun. A proposed measure is listed but does not count until it is in force. The site never shows a computed end date as if a source had stated it.
- **Coverage is by name, never by distance.** A township's moratorium covers projects whose sources place them in that township. A county's covers its unincorporated area: a project in an incorporated city or town is not counted, because that place zones for itself. If a project's municipality is unknown, a municipal restriction is not applied to it.
- **The list is not complete.** There is no national register of local moratoria. "None on record" is not proof there is none.

## Signals and the "Possible stop" flag

A signal is an unverified lead: a headline, or a change on a government page, that mentions a data center. **Signals never change a record, a count, a cost or a risk score.** They are shown separately and labeled "unverified" until a research run reads the underlying document.

**Where they come from** (`tracker daily`, every morning):

- **News headlines** from the GDELT Project's public article index for the last 48 hours. Only the link, outlet, date and headline are kept. The articles are not opened.
- **Feeds** of the few publishers whose terms allow automated reading.
- **Government pages** in `config/watchlist.yaml`. New documents on them are opened and searched for data centers and tracked project names. The first reading of a page is its baseline and raises nothing.

**Which outlets are shown.** The site shows headlines only from reviewed outlets: those in `config/news_outlets.yaml` and Tier 1 and 3 of the allowlist. Headlines from other outlets are kept for the research run and named in the digest, never shown. Press-release wires, aggregators and excluded sites are dropped. The same headline in several outlets is one syndicated story and is kept once.

**Class.** Fixed word rules sort each headline into stop, approval, construction, policy or other. "Stop" needs wording that says a project *was* denied, withdrawn, cancelled, halted or paused. A denial that someone wants, fears, recommends or will vote on is not a stop, and rejecting a moratorium is policy news. In government documents, the passage must be about the data center itself and state an action, so another applicant's denial or a resident's comment does not count.

**Matching to a project** uses fixed rules, with the confidence each one carries:

| Rule | Confidence |
|---|---|
| The project's own name or alias | 0.95 (0.85 if the state is unknown; 0.55 for a bare "Project X" code name) |
| Its company, and its town or county | 0.85 (0.50 if the same company already operates a site there, since the story may be about that one) |
| Its town, when it is the only tracked pipeline project there | 0.70 |
| Its county, under the same condition | 0.60 |
| Its company and state, both in the headline, when that is its only one there | 0.50 |

Open headlines that matched nothing are tried again whenever the records are rebuilt, so a project added later picks up its earlier news. If several tracked projects share the place, none is picked and the signal shows only the place. If the state is uncertain, a place match is capped at 0.50.

**"Possible stop: unverified"** appears on a planned or under-construction project when, within 7 days:

- two independent reviewed outlets carry a "stop" signal for it (different outlets and different headlines, each matched at 0.60 or more); or
- one government page does, and names the project or its company (0.85 or more).

The flag adds no risk points and does not change the status. It clears when a research run has read the documents and closed the signals.

**Limits.** GDELT does not cover every local paper, and headlines can mislead. Most places with tracked projects have no agenda page that can be read automatically: on 2026-12-15, 56 of 179 pipeline projects were in a town or county with a watched page (docs/SOURCES.md). No signal is not evidence that nothing happened.

## Risk indicator

A rule-based score from 0 to 100 for planned and under-construction projects. **It is not a probability.** Operating projects show "n/a" and stopped projects show their outcome. Weights, caps and tiers are in [`config/risk_config.yaml`](../config/risk_config.yaml); the rules are in `tracker/risk/engine.py`.

Tiers: 0–24 Low, 25–49 Elevated, 50–74 High, 75–100 Critical. Low has no ring.

### Principles

1. **No source, no points.** Every component lists the sources behind it.
2. **Unknown is not safe.** A fact no source states scores 0 (or the lowest value that fits what is known), is listed under "Not known", and lowers data completeness. Below 50% the tier is labeled "limited data". Read a Low score with limited data as "not enough is known".
3. **Unverified news never adds points.**

**Data completeness** is the share of ten inputs that a source states: state policy, local policy, zoning path, approval status, opposition or litigation, end user, site control, power supply, permit applications, and dated milestones.

### Factors

| Group (cap) | Factor | Points | Applied when a source shows |
|---|---|---|---|
| State policy (25) | Statewide pause in effect | 25 | an order or law now pausing approvals |
| | Existing state pause applies | 20 | a pause for a class of project this one belongs to. If it depends on size and no source gives the size, it is not applied and state policy counts as unknown. |
| | Pause pledged | 15 | a pledge by the governor or governor-elect, no order yet |
| | Conditional moratorium | 12 | pledged or in effect until conditions are met |
| | Tax incentive paused or ended | 5 | |
| | Rules tightening | 3 | |
| | *Half the state points* | ×0.5 | every state permit on record is issued **and** power is secured |
| Local (30) | Ban covers the site | 30 | |
| | Active moratorium | 20 | it covers the site. If it applies only above a size no source gives, it is not applied. It counts at the exempt rate when the project is already approved and no source says whether approved projects are covered, or when it covers only projects that need a board vote and no source says whether this one does. In each case local policy counts as unknown. |
| | Ban or moratorium, project exempt or coverage unclear | 8 | the text exempts pending, approved or by-right projects, or the project is already under construction |
| | Discretionary approval not granted | 10 | it needs a rezoning, conditional use permit or annexation, and a source puts it at the announced or application stage. If no source gives a stage, approval status is unknown and adds nothing. |
| | Earlier denial or withdrawal | 8 | at this site, or a stopped record of the same developer in the same county |
| | Ballot measure | 10 | passed or pending, when it is not itself a ban |
| Opposition and legal (20) | Organized opposition group | 8 | a named or clearly described group |
| | Officials oppose | 10 | an opposing vote, resolution or public statement |
| | Litigation pending | 8 | a suit or appeal not described as dismissed, settled or resolved |
| Fundamentals (25) | No disclosed end user | 8 | a source **says** the end user is not named. Silence in the sources is "unknown". |
| | No site control | 6 | a source says the land is not bought or under contract. A purchase contract or option counts as control. |
| | Power not secured | 8 | power is in queue, not arranged or paused, or a grid operator's pause covers the project's grid |
| | No application filed | 3 | announced only, with no application or permit on record |
| | No milestone in 18+ months | 6 | the latest dated milestone, permit or status document is more than 18 months old. A date given only as a month or year counts from the end of that period. Map-extract dates do not count. |
| Mitigants | Under construction with power confirmed | −10 | power is on, or is secured with a stated date |
| | By-right zoning | −5 | |

Each factor counts once. When a group exceeds its cap, the largest factors count first and the detail panel shows what was cut. The total never goes below 0 or above 100.

### Tuning

Change a weight only in `config/risk_config.yaml`, raise `version`, write the reason in [BACKTEST.md](BACKTEST.md), and rerun `python -m tracker backtest`.
