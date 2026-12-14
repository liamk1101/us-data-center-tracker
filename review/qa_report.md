# Data QA report

Generated 2026-12-14 23:56 UTC. 1131 records, 17 cited sources.

## Provenance

- Fields without a source: **0**
- Records flagged for human review (possible duplicates): **0**
- Fields where sources differ: **8**
- Facts waiting for human confirmation (`python -m tracker review`): **1**
- Proposed changes rejected by the gate (`review/rejected.json`): **2**
- Records held back (no usable location or incomplete): **16**

## Records by status

| Status | Records |
|---|---|
| operating | 1090 |
| planned | 6 |
| stopped | 4 |
| under_construction | 31 |

## Records by origin

| Datasets | Records |
|---|---|
| epoch | 48 |
| epoch + osm + pnnl | 5 |
| epoch + pnnl | 13 |
| new | 4 |
| osm | 25 |
| osm + pnnl | 293 |
| pnnl | 743 |

## Location precision

| Precision | Records |
|---|---|
| county | 1 |
| exact | 969 |
| municipality | 30 |
| street | 131 |

Approximate locations (hollow dots): 33

## Pipeline coverage

- Pipeline records (planned + under construction): 37
- With a disclosed cost: 0
- With a third-party cost estimate: 0
- With MW: 0

## Field fill rates

| Field | Records | Share |
|---|---|---|
| lat | 1131 | 100% |
| lon | 1131 | 100% |
| location_precision | 1131 | 100% |
| state | 1131 | 100% |
| status | 1131 | 100% |
| status_as_of | 1127 | 100% |
| county | 1100 | 97% |
| county_fips | 1100 | 97% |
| name | 932 | 82% |
| buildings | 880 | 78% |
| status_detail | 813 | 72% |
| operator | 642 | 57% |
| address | 253 | 22% |
| municipality | 228 | 20% |
| aliases | 193 | 17% |
| owner | 70 | 6% |
| mw_facility | 55 | 5% |
| cost_estimate_usd | 54 | 5% |
| cost_estimate_by | 54 | 5% |
| mw_basis | 54 | 5% |
| construction_start_date | 51 | 5% |
| end_user | 22 | 2% |
| stage | 12 | 1% |
| zoning_path | 3 | 0% |
| developer | 2 | 0% |
| cost_disclosed_usd | 2 | 0% |
| cost_basis | 2 | 0% |
| acres | 2 | 0% |
| decision_date | 2 | 0% |
| officials_opposed | 2 | 0% |
| announced_date | 1 | 0% |
| approval_date | 1 | 0% |
| site_control | 1 | 0% |

## Records by state

| State | Records |
|---|---|
| TX | 179 |
| VA | 160 |
| CA | 83 |
| AZ | 53 |
| NJ | 49 |
| OR | 48 |
| IL | 46 |
| OH | 44 |
| GA | 43 |
| WA | 31 |
| NY | 28 |
| CO | 25 |
| TN | 20 |
| MO | 19 |
| NC | 19 |
| IA | 18 |
| NV | 17 |
| FL | 16 |
| IN | 16 |
| MN | 16 |
| NE | 16 |
| PA | 16 |
| UT | 16 |
| WI | 15 |
| NM | 14 |
| MD | 13 |
| MI | 13 |
| WY | 12 |
| AL | 10 |
| OK | 10 |
| SC | 9 |
| KS | 7 |
| KY | 6 |
| CT | 5 |
| LA | 5 |
| ND | 5 |
| ID | 4 |
| MA | 4 |
| MS | 4 |
| ME | 3 |
| MT | 3 |
| NH | 3 |
| AR | 2 |
| SD | 2 |
| WV | 2 |
| DC | 1 |
| VT | 1 |

## Sources differ

| Id | Name | Field |
|---|---|---|
| dc-3zzuzgqufg | PowerHouse Pacific Building 1 | status |
| dc-5dw77p7up3 | Holt Economic Opportunity Park | mw_facility |
| dc-5gegwhgror | NTT Ashburn Campus | status |
| dc-77f2ywfrsu | CloudHQ LC11 | status |
| dc-aid55z6xag | Meta Bowling Green | status |
| dc-e2okidnbkf | Cologix ASH1 | status |
| dc-lvrgabkgtl | PowerHouse Pacific Building 3 | status |
| dc-rno2minuo7 | PowerHouse Pacific Building 2 | status |

## Held back

| Key | Name | Reason |
|---|---|---|
| epoch:AWS New Albany |  | address could not be geocoded: 13360 Miller Rd NW |
| epoch:Amazon Madison Mega Site |  | address could not be geocoded: Amazon Data Services Inc, Madison Mega Site Nissan Parkway and Highway 22 Canton, Mississippi Madison County |
| epoch:Anthropic Barber Lake |  | no address in Epoch data; location not stated |
| epoch:Google Kansas City East |  | no address in Epoch data; location not stated |
| epoch:Google Papillion |  | address could not be geocoded: 14651-15249 Gold Coast Rd 68138 Papillion Nebraska, USA |
| epoch:Google Pryor (North) |  | address could not be geocoded: 4581 Webb St, Pryor, OK 74361 |
| epoch:Google Storey County |  | no address in Epoch data; location not stated |
| epoch:Meta Huntsville |  | address could not be geocoded: 5400 Prosperity Dr NW, Toney, AL |
| epoch:Meta Hyperion |  | address could not be geocoded: Holly Ridge, LA 71269 |
| epoch:OpenAI Stargate Michigan |  | no address in Epoch data; location not stated |
| epoch:OpenAI Stargate Milam |  | no address in Epoch data; location not stated |
| epoch:OpenAI Stargate New Mexico |  | no address in Epoch data; location not stated |
| epoch:OpenAI Stargate Wisconsin |  | no address in Epoch data; location not stated |
| new:wildcat-ridge-pa |  | incomplete research record: missing ['status'] |
| pnnl:building/365941471 |  | outside the 50 states and DC (state PR); not mapped |
| pnnl:point/10014176940 | Microsoft | outside the 50 states and DC (state PR); not mapped |

## Rejected by the gate

| Target | Field | Value | URL | Reason |
|---|---|---|---|---|
| new:delhi-township-mi | cost_disclosed_usd | 10000000000 | https://www.bridgemi.com/michigan-environment-watch/michigan-township- | number 10000000000 not found in excerpt |
| new:westfield-ma | name | Servistar Data Center | https://www.cityofwestfield.org/AgendaCenter/ViewFile/Minutes/_0618202 | excerpt not found on the source page |

## Waiting for human confirmation

| Target | Field | Value | URL |
|---|---|---|---|
| new:wildcat-ridge-pa | status | stopped | https://www.wvia.org/news/local/2026-11-20/data-center-developer-appea |
