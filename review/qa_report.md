# Data QA report

Generated 2027-01-01 19:24 UTC. 1311 records, 363 cited sources.

## Provenance

- Fields without a source: **0**
- Records flagged for human review (possible duplicates): **24**
- Fields where sources differ: **74**
- Facts waiting for human confirmation (`python -m tracker review`): **21**
- Proposed changes rejected by the gate (`review/rejected.json`): **6**
- Records held back (no usable location or incomplete): **20**
- Records showing "Possible stop: unverified": **0**
- Open signals: **579** (81 on tracked projects, 248 from outlets not yet reviewed and kept off the site)

## Records by status

| Status | Records |
|---|---|
| operating | 1072 |
| planned | 134 |
| stopped | 7 |
| under_construction | 98 |

## Records by origin

| Datasets | Records |
|---|---|
| epoch | 48 |
| epoch + osm | 1 |
| epoch + osm + pnnl | 17 |
| new | 143 |
| osm | 67 |
| osm + pnnl | 1032 |
| pnnl | 3 |

## Location precision

| Precision | Records |
|---|---|
| county | 56 |
| exact | 1007 |
| municipality | 86 |
| street | 162 |

Approximate locations (hollow dots): 144

## Pipeline coverage

- Pipeline records (planned + under construction): 232
- With a disclosed cost: 58
- With a third-party cost estimate: 0
- With MW: 15

## Pipeline coverage by state

Pipeline = planned + under construction. *Researched* = has at least one fact from a cited document (not only datasets). *Any date* = announced, application, approval, construction start or end (actual or expected). *Completion* = a construction end date (actual or expected).

| State | Pipeline | Researched | With cost | With MW | Any date | Completion | Stopped |
|---|---|---|---|---|---|---|---|
| VA | 66 | 36 (55%) | 2 (3%) | 0 (0%) | 17 (26%) | 0 (0%) | 3 |
| TX | 55 | 43 (78%) | 41 (75%) | 1 (2%) | 40 (73%) | 31 (56%) | 1 |
| GA | 34 | 26 (76%) | 3 (9%) | 2 (6%) | 4 (12%) | 2 (6%) | 0 |
| OH | 16 | 10 (62%) | 5 (31%) | 2 (12%) | 5 (31%) | 0 (0%) | 0 |
| PA | 16 | 16 (100%) | 4 (25%) | 6 (38%) | 6 (38%) | 1 (6%) | 0 |
| AZ | 13 | 8 (62%) | 1 (8%) | 2 (15%) | 5 (38%) | 1 (8%) | 0 |
| IL | 4 | 0 (0%) | 0 (0%) | 0 (0%) | 0 (0%) | 0 (0%) | 0 |
| WI | 4 | 0 (0%) | 0 (0%) | 0 (0%) | 0 (0%) | 0 (0%) | 0 |
| AL | 3 | 0 (0%) | 0 (0%) | 0 (0%) | 0 (0%) | 0 (0%) | 0 |
| SC | 3 | 0 (0%) | 0 (0%) | 0 (0%) | 0 (0%) | 0 (0%) | 0 |
| WA | 3 | 0 (0%) | 0 (0%) | 0 (0%) | 0 (0%) | 0 (0%) | 0 |
| IN | 2 | 0 (0%) | 0 (0%) | 0 (0%) | 0 (0%) | 0 (0%) | 0 |
| LA | 2 | 1 (50%) | 1 (50%) | 1 (50%) | 1 (50%) | 0 (0%) | 0 |
| WY | 2 | 0 (0%) | 0 (0%) | 0 (0%) | 0 (0%) | 0 (0%) | 0 |
| CA | 1 | 0 (0%) | 0 (0%) | 0 (0%) | 0 (0%) | 0 (0%) | 0 |
| KS | 1 | 1 (100%) | 0 (0%) | 0 (0%) | 1 (100%) | 0 (0%) | 0 |
| MI | 1 | 1 (100%) | 1 (100%) | 0 (0%) | 0 (0%) | 0 (0%) | 1 |
| MS | 1 | 0 (0%) | 0 (0%) | 0 (0%) | 0 (0%) | 0 (0%) | 0 |
| NE | 1 | 0 (0%) | 0 (0%) | 0 (0%) | 0 (0%) | 0 (0%) | 0 |
| NM | 1 | 0 (0%) | 0 (0%) | 0 (0%) | 0 (0%) | 0 (0%) | 0 |
| NV | 1 | 0 (0%) | 0 (0%) | 0 (0%) | 0 (0%) | 0 (0%) | 0 |
| OR | 1 | 0 (0%) | 0 (0%) | 0 (0%) | 0 (0%) | 0 (0%) | 0 |
| WV | 1 | 1 (100%) | 0 (0%) | 1 (100%) | 0 (0%) | 0 (0%) | 0 |
| CO | 0 | 0 | 0 | 0 | 0 | 0 | 1 |
| MA | 0 | 0 | 0 | 0 | 0 | 0 | 1 |

## Field fill rates

| Field | Records | Share |
|---|---|---|
| lat | 1311 | 100% |
| lon | 1311 | 100% |
| state | 1311 | 100% |
| status | 1311 | 100% |
| county | 1271 | 97% |
| county_fips | 1266 | 97% |
| status_as_of | 1168 | 89% |
| name | 1097 | 84% |
| buildings | 932 | 71% |
| address | 797 | 61% |
| municipality | 768 | 59% |
| operator | 697 | 53% |
| aliases | 257 | 20% |
| status_detail | 137 | 10% |
| owner | 133 | 10% |
| stage | 86 | 7% |
| developer | 85 | 6% |
| construction_start_date | 77 | 6% |
| mw_facility | 74 | 6% |
| mw_basis | 73 | 6% |
| cost_disclosed_usd | 62 | 5% |
| cost_basis | 62 | 5% |
| acres | 61 | 5% |
| cost_estimate_usd | 59 | 5% |
| cost_estimate_by | 59 | 5% |
| sq_ft | 49 | 4% |
| zoning_path | 40 | 3% |
| permits | 37 | 3% |
| construction_end_date | 35 | 3% |
| end_user | 32 | 2% |
| approval_date | 19 | 1% |
| utility | 17 | 1% |
| application_date | 16 | 1% |
| announced_date | 10 | 1% |
| site_control | 7 | 1% |
| decision_date | 6 | 0% |
| officials_opposed | 4 | 0% |
| litigation | 4 | 0% |
| energization_status | 3 | 0% |
| power_status | 2 | 0% |
| iso_rto | 2 | 0% |
| opposition_groups | 2 | 0% |
| mw_it | 2 | 0% |
| cost_announced_date | 2 | 0% |
| interconnection_status | 1 | 0% |
| prior_denial | 1 | 0% |
| energization_date | 1 | 0% |

## Records by state

| State | Records |
|---|---|
| TX | 221 |
| VA | 201 |
| CA | 84 |
| GA | 72 |
| AZ | 62 |
| OH | 58 |
| NJ | 49 |
| OR | 49 |
| IL | 48 |
| WA | 38 |
| PA | 31 |
| NY | 29 |
| CO | 25 |
| IA | 21 |
| MO | 21 |
| TN | 20 |
| NC | 19 |
| NV | 18 |
| WI | 18 |
| FL | 16 |
| IN | 16 |
| MN | 16 |
| NE | 16 |
| UT | 16 |
| MD | 14 |
| NM | 14 |
| AL | 13 |
| MI | 13 |
| WY | 12 |
| SC | 11 |
| OK | 10 |
| KS | 8 |
| KY | 6 |
| CT | 5 |
| LA | 5 |
| MA | 5 |
| ND | 5 |
| ID | 4 |
| MS | 4 |
| ME | 3 |
| MT | 3 |
| NH | 3 |
| WV | 3 |
| AR | 2 |
| SD | 2 |
| DC | 1 |
| VT | 1 |

## Open signals on tracked projects (unverified)

| Date | Class | Headline | Outlet | Project | Match | Signal |
|---|---|---|---|---|---|---|
| 2027-01-01 | other | Cochise County to hear SpaceX data center appeals Jan. 15 | eacourier.com | SpaceX Cochise Supercompute Campus | 0.85 | sig-f15e7cca4de3 |
| 2027-01-01 | other | Google's Botetourt County data center: A 2026 recap of the project and debate | wsls.com | Google Data Center Campus in Botetourt County | 0.6 | sig-185e56600fea |
| 2026-12-30 | policy | Botetourt County, Virginia: Notice of January 11th Planning Commission Work Session at 5pm | botetourtva.gov | Google Data Center Campus in Botetourt County | 0.6 | sig-f46e67519e27 |
| 2026-12-30 | policy | Judge puts Saline Township data center tax break on hold | wemu.org | The Barn Data Center | 0.7 | sig-dcd89dc6602f |
| 2026-12-30 | policy | Judge temporarily freezes tax break for $43B Oracle, OpenAI data center near Saline | mlive.com | The Barn Data Center | 0.85 | sig-b44e0fe5c2ac |
| 2026-12-30 | policy | Why a woman fighting a tax break for Oracle, OpenAI data center sued Saline Township | mlive.com | The Barn Data Center | 0.85 | sig-a2baf63dc3b5 |
| 2026-12-30 | policy | City of Sidney, Ohio: Proposed data center FAQ (page changed) | sidneyoh.com | Project Galaxy | 0.6 | sig-85bb4c3b76c1 |
| 2026-12-29 | other | Botetourt County, Virginia: Agenda Center (Board of Supervisors, Planning Commission) | botetourtva.gov | Google Data Center Campus in Botetourt County | 0.85 | sig-eef8637fbee8 |
| 2026-12-29 | other | Christmas Eve filings reveal plans for sprawling data center development in Hockley | click2houston.com | Serverfarm HTX2 | 0.7 | sig-d0e09835bc46 |
| 2026-12-29 | policy | Adams County, Ohio: Amazon data center page (page changed) | amazon.adamscountyoh.gov | Adams County data center campus | 0.85 | sig-af8988a02c86 |
| 2026-12-29 | other | SB Energy IPO delay could affect $500B Ohio AI data center | newswatchman.com | PORTS Technology Campus | 0.5 | sig-a699355ad387 |
| 2026-12-29 | approval | Botetourt supervisors approve revised Google data center agreement after contentious hearing | wsls.com | Google Data Center Campus in Botetourt County | 0.85 | sig-87c957e388bc |
| 2026-12-29 | approval | Botetourt supervisors approve revised Google data center agreement despite public pushback | wset.com | Google Data Center Campus in Botetourt County | 0.85 | sig-1a27c9b72689 |
| 2026-12-29 | other | Cochise County will hear four appeals of land use approval for Space X Colossus 3 data center | kjzz.org | SpaceX Cochise Supercompute Campus | 0.6 | sig-19aa0e6cd821 |
| 2026-12-28 | policy | Jefferson County drafting data center ordinance | wdtimes.com | Proposed Data Center in Johnson Creek | 0.6 | sig-f147215f29c1 |
| 2026-12-28 | policy | Houston City Council Jumps On Data Center Regulation Bandwagon As Elections Approach | ktrh.iheart.com | Serverfarm CTX2 | 0.7 | sig-47ab5895cde9 |
| 2026-12-26 | stop | SpaceX rejects pause for cranes at Arizona data center | tucson.com | SpaceX Cochise Supercompute Campus | 0.5 | sig-e62bfdf7b1ff |
| 2026-12-25 | other | Crashes on a Louisiana road have grown by 3,000% since Meta data center construction | ksmu.org | Meta Richland Parish Data Center | 0.5 | sig-6e0083c93def |
| 2026-12-25 | policy | Marana council postpones its data center regulation waiver | insidetucsonbusiness.com | Luckett Road North and South Data Centers | 0.7 | sig-3f61efd949f2 |
| 2026-12-25 | other | Louisiana Landowners Contest Power Line Linked to Meta Data Center | econotimes.com | Meta Richland Parish Data Center | 0.5 | sig-16c6ff6a2912 |
| 2026-12-24 | approval | Approval of $50B Arizona SpaceX data center challenged | tucson.com | SpaceX Cochise Supercompute Campus | 0.5 | sig-dcc975ec2e35 |
| 2026-12-24 | policy | Judge lifts construction pause on PAX-1 data center pending January hearing | wgal.com | Pennsylvania Digital 1 (PAX-1) | 0.85 | sig-3507f1f39b0f |
| 2026-12-23 | other | The Richland Parish Data Center, the Legislature and a possible run for governor; Lt. Gov. Nungesser speaks wi | knoe.com | Meta Richland Parish Data Center | 0.6 | sig-dd4a99083ea6 |
| 2026-12-23 | other | Public Hearing Scheduled For Mason County Data Center Water Permit-West Virginia Public Broadcasting | wvpublic.org | Monarch Cloud Campus | 0.6 | sig-6d52ecb9e6ad |
| 2026-12-22 | approval | By-right data centers along Henrico border earn recommendation of approval from Goochland Planning Commission | henricocitizen.com | Tuckahoe Technology Park | 0.6 | sig-e2e11e9fdd47 |
| 2026-12-22 | stop | Cumberland County judge pauses PAX-1 data center construction | wgal.com | Pennsylvania Digital 1 (PAX-1) | 0.95 | sig-9f0c3b5a0182 |
| 2026-12-22 | other | SpaceX data center plan sparks fears for Arizona cranes | tucson.com | SpaceX Cochise Supercompute Campus | 0.5 | sig-901a69455831 |
| 2026-12-22 | policy | Adams County, Ohio: Amazon data center page (page changed) | amazon.adamscountyoh.gov | Adams County data center campus | 0.85 | sig-8029993585af |
| 2026-12-22 | other | Palo council votes 5-0 to annex Linn County land tied to proposed Google data center | cbs2iowa.com | Google Cedar Rapids | 0.85 | sig-485dab5248a6 |
| 2026-12-22 | policy | PAX-1 Data Center construction on pause | witf.org | Pennsylvania Digital 1 (PAX-1) | 0.95 | sig-019afabc5808 |
| 2026-12-21 | other | Nscale West Virginia Data Centre Collapse: Nscale Data Centre for Anthropic Suffers Partial Collapse Amid Fina | telecom.economictimes.indiatimes.com | Monarch Cloud Campus | 0.5 | sig-f03038f7b4d1 |
| 2026-12-21 | stop | Judge pauses construction of controversial PAX-1 data center in Cumberland County | wpsu.org | Pennsylvania Digital 1 (PAX-1) | 0.95 | sig-db509cf08b0b |
| 2026-12-21 | policy | Houston considers new regulations for data centers, including noise and water protections | khou.com | Serverfarm CTX2 | 0.7 | sig-d66642a536a3 |
| 2026-12-21 | policy | Part Of Structure Collapsed At Mason County Data Center Before Work Pause-West Virginia Public Broadcasting | wvpublic.org | Monarch Cloud Campus | 0.6 | sig-8a12d6047e2e |
| 2026-12-21 | stop | Judge halts work on first PAX-1 data center campus | cumberlink.com | Pennsylvania Digital 1 (PAX-1) | 0.85 | sig-5751825ec002 |
| 2026-12-21 | other | SB Energy offers Ohio neighbors payments for silence on giant data center | asia.nikkei.com | PORTS Technology Campus | 0.5 | sig-3c4bb0fec009 |
| 2026-12-21 | approval | Temple City Council approves deal for second Meta data center, gives details on next steps | kcentv.com | Temple Data Center | 0.7 | sig-28b53e6d7f3e |
| 2026-12-19 | policy | Louisiana Illuminator: Regulators advance Entergy's expanded power plans for Meta data center | magnoliareporter.com | Meta Richland Parish Data Center | 0.5 | sig-cc3c05c2ce31 |
| 2026-12-19 | policy | Judge orders pause to construction of Cumberland County data center | witf.org | Pennsylvania Digital 1 (PAX-1) | 0.6 | sig-b47915d3002a |
| 2026-12-18 | policy | Union City considers data center ban via moratorium | whio.com | Project Flyer | 0.7 | sig-fcc3282865bb |
| 2026-12-18 | approval | Goochland Planning Commission advances data center restrictions, keeps by-right development in some areas | 12onyourside.com | Tuckahoe Technology Park | 0.6 | sig-af0843a86b84 |
| 2026-12-18 | approval | Marana OKs data center as Pima County tightens rules | tucson.com | Luckett Road North and South Data Centers | 0.7 | sig-8b1d6703dcc9 |
| 2026-12-18 | policy | Project Flyer halted by 180-day moratorium vote. | whio.com | Project Flyer | 0.95 | sig-7ee26eea88fc |
| 2026-12-18 | policy | Higher power bills hit Lancaster County electricity customers as data centers drive up grid costs | lancasteronline.com | CoreWeave Lancaster Greenfield site | 0.6 | sig-62822f49df90 |
| 2026-12-18 | approval | Louisiana clears Entergy's plans for Meta data center | arkansasonline.com | Meta Richland Parish Data Center | 0.5 | sig-4fb4a17f3ac8 |
| 2026-12-18 | other | Botetourt County, Virginia: Special Meeting of the Botetourt County Board of Supervisors | botetourtva.gov | Google Data Center Campus in Botetourt County | 0.85 | sig-34c0a33a42bb |
| 2026-12-18 | approval | FERC approves pipeline for Project Jupiter data center | abqjournal.com | Project Jupiter | 0.95 | sig-2768913bca67 |
| 2026-12-18 | policy | Botetourt County, Virginia: Economic Development Authority Special Meeting Agenda-December 29, 2026 | botetourtva.gov | Google Data Center Campus in Botetourt County | 0.6 | sig-032191c6a241 |
| 2026-12-17 | policy | State approves major tax break for Saline Township data center | wxyz.com | The Barn Data Center | 0.7 | sig-f63524236e4c |
| 2026-12-17 | other | Harlingen residents weigh in on proposed data center rules | krgv.com | Project HRL 101 | 0.7 | sig-e3579a375795 |
| 2026-12-17 | policy | Louisiana regulators greenlight 7 new Entergy gas plants for Meta | utilitydive.com | Meta Richland Parish Data Center | 0.5 | sig-d6b4451e0745 |
| 2026-12-17 | approval | Federal energy commission approves pipeline to power Project Jupiter data center | kvia.com | Project Jupiter | 0.95 | sig-d2796c55c37e |
| 2026-12-17 | other | Mason County data center project faces landslide red flags | herald-dispatch.com | Monarch Cloud Campus | 0.6 | sig-c73de3faf6df |
| 2026-12-17 | other | Meta Data Center in Richland Parish causing sales tax boom in NELA: Data shows | knoe.com | Meta Richland Parish Data Center | 0.85 | sig-b769394b8c15 |
| 2026-12-17 | other | Richland Parish teachers receiving massive bonuses due to sales tax revenue generated from Meta data center co | louisianaradionetwork.com | Meta Richland Parish Data Center | 0.85 | sig-8f48536f4ea8 |
| 2026-12-17 | policy | Adams County, Ohio: Amazon data center page (page changed) | amazon.adamscountyoh.gov | Adams County data center campus | 0.85 | sig-7beb0cec3147 |
| 2026-12-17 | other | Company behind Eagle Mountain data center purchases nearly 300 acres of surrounding land | ksl.com | QTS Eagle Mountain | 0.7 | sig-6e3b96dff413 |
| 2026-12-17 | approval | LPSC approves Entergy project to supply power to Meta data center in Richland Parish | louisianaradionetwork.com | Meta Richland Parish Data Center | 0.85 | sig-39d12466a309 |
| 2026-12-17 | approval | Louisiana PSC votes 4-1 to approve Entergy plan for gas plants to power Richland Parish data center | ksla.com | Meta Richland Parish Data Center | 0.6 | sig-16477d304534 |
| 2026-12-17 | approval | Louisiana PSC approves $13 billion power plant expansion for Meta data center | ktbs.com | Meta Richland Parish Data Center | 0.5 | sig-160010769cc7 |
| 2026-12-16 | other | Opponents rally against Entergy Louisiana power project for Meta data center | ksla.com | Meta Richland Parish Data Center | 0.5 | sig-fed7a1ebb625 |
| 2026-12-16 | approval | Louisiana approves Entergy's $15B plans for Meta data center | theadvocate.com | Meta Richland Parish Data Center | 0.5 | sig-f24496d003e5 |
| 2026-12-16 | other | Louisiana Teachers Get Second Round Of Huge Bonuses Fueled By Meta Data Center | dailycaller.com | Meta Richland Parish Data Center | 0.5 | sig-e87c219e25c8 |
| 2026-12-16 | other | Harlingen commissioners to hold workshop on proposed data center rules | krgv.com | Project HRL 101 | 0.7 | sig-d3f150c57883 |
| 2026-12-16 | policy | Houston city council member proposes ordinance to regulate data centers | abc13.com | Serverfarm CTX2 | 0.7 | sig-ccadde5dfcbf |
| 2026-12-16 | other | Louisiana Public Service Commission to vote today on Meta data center power plant expansion | louisianaradionetwork.com | Meta Richland Parish Data Center | 0.5 | sig-c8e75346231e |
| 2026-12-16 | other | Botetourt County supervisors move forward with public hearing on new Google data center | wset.com | Google Data Center Campus in Botetourt County | 0.85 | sig-c361f6180cab |
| 2026-12-16 | other | Powhatan County, Virginia: Agenda Center | powhatanva.gov | Data Center Development on Page Road | 0.6 | sig-92767a351cbd |
| 2026-12-16 | other | Oracle announces completion of gigawatt-scale AI data center campus in Abilene | ktxs.com | OpenAI Stargate Shackelford | 0.5 | sig-69a52e65b97b |
| 2026-12-16 | approval | OpenAI Details $7.6M in Effingham County Community Grants-Effingham Herald | effinghamherald.net | Project Camellia | 0.85 | sig-62d3b4d6da3a |
| 2026-12-16 | other | What's next for Compass Datacenters in Shawnee County? | kmaj1440.com | CU-26-203 Compass Datacenters | 0.85 | sig-4d26f5ced6b5 |
| 2026-12-16 | approval | Michigan State Tax Commission approves exemption for Saline Township data center | wemu.org | The Barn Data Center | 0.7 | sig-2bd528922c31 |
| 2026-12-16 | other | Northeast Louisiana experiences record third quarter sales tax revenue due to Meta data center | louisianaradionetwork.com | Meta Richland Parish Data Center | 0.5 | sig-24a5d17817b4 |
| 2026-12-16 | approval | Marana Town Council approves data center agreement amid $350 million compensation claim | kold.com | Luckett Road North and South Data Centers | 0.7 | sig-1dd1ee1f76d4 |
| 2026-12-16 | approval | Marana approves deal to settle $350M land claim for data center | kvoa.com | Luckett Road North and South Data Centers | 0.7 | sig-0b74208b3cb3 |
| 2026-12-15 | policy | Union residents urge council to pause Panattoni data center project | daytondailynews.com | Project Flyer | 0.85 | sig-cde79c7469e5 |
| 2026-12-15 | other | 3 data centers underway in Cameron County as ERCOT projects massive spike in power grid | krgv.com | Project HRL 101 | 0.6 | sig-cdc974e4ed6e |
| 2026-12-15 | approval | Cumberland County PAX-1 data center advances amid neighbor concerns | witf.org | Pennsylvania Digital 1 (PAX-1) | 0.95 | sig-680128144620 |
| 2026-12-15 | stop | Shawnee County Planning Commission votes against recommending data center approval | wibw.com | CU-26-203 Compass Datacenters | 0.6 | sig-4b35756c925d |
| 2026-12-15 | policy | State approves tax break for $43B Oracle, OpenAI data center near Saline | themorningsun.com | The Barn Data Center | 0.85 | sig-27350457c5b0 |
| 2026-12-14 | stop | Company halts work at Mason County data center | newsandsentinel.com | Monarch Cloud Campus | 0.6 | sig-76f0e99344de |

## Possible duplicates (research records near another record of the same company)

Merging is done by a person only (`python -m tracker review`); these are not changed automatically.

| Research record | Name | Other record | Other name | Distance | Why |
|---|---|---|---|---|---|
| dc-223lqnsjyx | Serverfarm CTX2 | dc-7bvfqo3e35 | (unnamed) | 245 m | nearby |
| dc-3n6ekr2c2z | Haskell County Journey | dc-54mg7jhcjv | THM campus | 0 m | same company; both points approximate |
| dc-5ftqordmr5 | Stafford Technology Campus | dc-r3mauplpql | Centreport Gateway | 0 m | same company; both points approximate |
| dc-7ewqpxo264 | Simms Farm | dc-cscw6ze2vp | Eskimo Hill Technology Center | 0 m | same company; both points approximate |
| dc-7ewqpxo264 | Simms Farm | dc-cyomm7dr2t | Forest Lane Data Center | 0 m | same company; both points approximate |
| dc-7ewqpxo264 | Simms Farm | dc-ox6o6guv42 | Sisson South | 0 m | same company; both points approximate |
| dc-7g3yd52pwk | Equinix Atlanta Data Center | dc-ypenqn4vtl | Equinix AT06-AT07 Henderson Farms | 0 m | same company; both points approximate |
| dc-7ukxd77kva | Amazon Data Services, Inc ATL088 Campus | dc-525aj2ah7y | Amazon Web Services | 714 m | same company |
| dc-7ukxd77kva | Amazon Data Services, Inc ATL088 Campus | dc-awkcn6bdh2 | (unnamed) | 366 m | same company |
| dc-7ukxd77kva | Amazon Data Services, Inc ATL088 Campus | dc-ky3vxt2o5d | Atlanta, GA | 358 m | nearby |
| dc-atett4sdd4 | Lancium Abilene Clean Campus IX | dc-cf3dcdbdk6 | (unnamed) | 478 m | nearby |
| dc-cln5glgj52 | Project Boson | dc-qw4ikwm4wc | Project Gravity | 0 m | same company; both points approximate |
| dc-cscw6ze2vp | Eskimo Hill Technology Center | dc-cyomm7dr2t | Forest Lane Data Center | 0 m | same company; both points approximate |
| dc-cscw6ze2vp | Eskimo Hill Technology Center | dc-ox6o6guv42 | Sisson South | 0 m | same company; both points approximate |
| dc-cyomm7dr2t | Forest Lane Data Center | dc-ox6o6guv42 | Sisson South | 0 m | same company; both points approximate |
| dc-ebysvzxnzs | EDCAUS15 | dc-jkinoefvh5 | ECX AUSTIN DFW33220N | 344 m | nearby |
| dc-glkynbcqtn | Old Bermuda Data Center | dc-kt6kboesrs | Peanut LLC | 276 m | nearby |
| dc-gyxotzwoq2 | DFW20A | dc-qre3vmgdju | CyrusOne Data Center Campus | 275 m | nearby |
| dc-hngv4z6ovi | SAT89/90 Data Center | dc-yjktqtcyen | Microsoft SAT82 Data Center | 847 m | same company |
| dc-ibn5vhlxhj | 5C Data Center | dc-cku7mgg56s | LexisNexus Springfield | 250 m | nearby |
| dc-lxoha3oe7b | Vantage Data Centers TX22 | dc-vecttiz2ao | Vantage Data Centers TX21 | 623 m | same company |
| dc-mogzqv7ayv | Lake Anna Technology Campus | dc-odgpyjhpdl | North Creek Technology Campus | 0 m | same company; both points approximate |
| dc-ntxv3o33sw | Cranes Corner Data Center | dc-ozajhvumje | Enon Road Tech Park | 0 m | same company; both points approximate |
| dc-qm22wwsmni | Bridgefield Tech Center | dc-ricbdkjtal | Amazon IAD-114 | 1,752 m | same company |
| dc-ths7b6m4mf | Lavender Hill | dc-z6seoq4shm | (unnamed) | 338 m | same company |

## Sources differ

| Id | Name | Field |
|---|---|---|
| dc-27hlrwri7q | Vantage Data Centers AZ2 Campus | status |
| dc-3zzuzgqufg | PowerHouse Pacific Building 1 | status |
| dc-4aljrm552a | AWS | status |
| dc-4bqzobupiy | None | status |
| dc-4gl6dmmvl2 | Meta El Paso Data Center | status |
| dc-5dw77p7up3 | Holt Economic Opportunity Park | mw_facility |
| dc-5gegwhgror | NTT Ashburn Campus | status |
| dc-5jpfrdnga4 | PowerHouse CTP-02 | status |
| dc-62pjdrpub6 | None | developer |
| dc-6kkshgjlvg | Microsoft Fairwater AI Phase 2 | status |
| dc-745zsmwdfx | Gun Range | status |
| dc-77dqu3fhau | Compass Data Center | status |
| dc-77f2ywfrsu | CloudHQ LC11 | status |
| dc-7trnik5y4f | AWS Berwick | acres |
| dc-7trnik5y4f | AWS Berwick | mw_basis |
| dc-7trnik5y4f | AWS Berwick | mw_facility |
| dc-7trnik5y4f | AWS Berwick | municipality |
| dc-aid55z6xag | Meta Bowling Green | status |
| dc-asssq2mwjo | Meta Henrico Data Center | status |
| dc-awkcn6bdh2 | None | status |
| dc-b5yxwc52tr | EdgeConnex Data Center | status |
| dc-d6dbbslvb4 | None | status |
| dc-e2okidnbkf | Cologix ASH1 | status |
| dc-escsr6khfi | EdgeConneX Data Center | status |
| dc-f6suiv4ckd | Stream Chicago I | status |
| dc-frcpm34l7b | White Oak Technology Park 2 | status |
| dc-gnk5fjstnz | Aligned Data Centers | status |
| dc-go2a7ibky3 | None | status |
| dc-ib3437j5yr | Westlake Data Center | status |
| dc-imgt6dmuo6 | Stack Infrastructure - POR03 | status |
| dc-j5b6z6uovn | Project Jade Data Center | status |
| dc-jcbtgje6ri | Atlanta West | address |
| dc-liijjicmac | Switch Las Vegas 11 | status |
| dc-lot4aonhev | CoreWeave Lancaster Greenfield site | status_detail |
| dc-lv5mdbbkqr | Pennsylvania Digital 1 (PAX-1) | status |
| dc-lvrgabkgtl | PowerHouse Pacific Building 3 | status |
| dc-m2bqrgjpdf | Compass Data Center | status |
| dc-mecarf3f4l | Stack Infrastructure PHX02 Campus | status |
| dc-nb5p5ekltl | Atlanta III | status |
| dc-netlgopjld | None | status |
| dc-o5z6qe6gck | None | developer |
| dc-ob2iuiowsk | QTS NAL 2 DC1 | status |
| dc-ox5rupgttu | Google | status |
| dc-pbtaf3tcki | DC4 | status |
| dc-q2uj4co6vl | Meta Richland Parish Data Center | status |
| dc-qcp7gmna32 | None | status |
| dc-qnp7632zj7 | Project Jupiter | status |
| dc-qy4x663qr2 | The Barn Data Center | cost_disclosed_usd |
| dc-qy4x663qr2 | The Barn Data Center | status |
| dc-r3ods6qazu | None | status |
| dc-r45fquqmwe | Fermi Matador | status |
| dc-r6qh4p6y5i | Meta Beaver Dam Data Center | status |
| dc-rfzhsmjvyb | Compass Data Center | status |
| dc-rhjg6snp6p | Google Lincoln Data Center | status |
| dc-rno2minuo7 | PowerHouse Pacific Building 2 | status |
| dc-rtohd4t5e4 | AWS Canton Data Center | status |
| dc-rv7ghhrj6d | LCO 1 | status |
| dc-rwgk3tffoi | Microsoft Goodyear Airpark Campus | status |
| dc-s56anoxwdm | AWS | status |
| dc-t7mwdxpyt5 | Meta Aiken Data Center | status |
| dc-usdevhlfzw | Coreweave Helios | owner |
| dc-uu254755yj | Prime Data Centers | status |
| dc-uwqhjm2rj6 | Stack Infrastructure | status |
| dc-v6sotky2mx | Project Galaxy | developer |
| dc-vlc2o77wbb | Microsoft EAT02 | status |
| dc-wy5i6rfqcf | CyrusOne Data Centre Campus | address |
| dc-wzzmrupjag | Compass PHX II | status |
| dc-xc57c66dvs | None | status |
| dc-yax54fn3th | Kline Township Data Center Development | acres |
| dc-yjvk7aurve | DFW2-DC1 Project | status |
| dc-ysvlls6c47 | Microsoft CHI11 Data Center | status |
| dc-yv2lgojsz7 | Meta Rosemount | status |
| dc-yvyzial5wp | PowerHouse CTP-03 | status |
| dc-z2hw5lela3 | Meta Cheyenne Data Center | status |

## Flagged for review

| Id | Name | Flags |
|---|---|---|
| dc-3if7oedzpx | Compass Data Center | possible_duplicate:dc-4dr3x4t4e3; possible_duplicate:dc-77dqu3fhau; possible_duplicate:dc-euzlkpc4mb; possible_duplicate:dc-gibtufo3qc; possible_duplicate:dc-imkj52udwd; possible_duplicate:dc-m2bqrgjpdf; possible_duplicate:dc-odg6mr3gp5; possible_duplicate:dc-rfzhsmjvyb; possible_duplicate:dc-sxfopizgmh; possible_duplicate:dc-u4jupuzpsc |
| dc-4dr3x4t4e3 | Compass Data Center | possible_duplicate:dc-3if7oedzpx; possible_duplicate:dc-77dqu3fhau; possible_duplicate:dc-euzlkpc4mb; possible_duplicate:dc-gibtufo3qc; possible_duplicate:dc-imkj52udwd; possible_duplicate:dc-m2bqrgjpdf; possible_duplicate:dc-odg6mr3gp5; possible_duplicate:dc-rfzhsmjvyb; possible_duplicate:dc-sxfopizgmh; possible_duplicate:dc-u4jupuzpsc |
| dc-4jibaakaip | Anthropic-Amazon New Carlisle | possible_duplicate:dc-e44ffno6ul; possible_duplicate:dc-rhauukol6n |
| dc-525aj2ah7y | Amazon Web Services | possible_duplicate:dc-awkcn6bdh2 |
| dc-77dqu3fhau | Compass Data Center | possible_duplicate:dc-3if7oedzpx; possible_duplicate:dc-4dr3x4t4e3; possible_duplicate:dc-euzlkpc4mb; possible_duplicate:dc-gibtufo3qc; possible_duplicate:dc-imkj52udwd; possible_duplicate:dc-m2bqrgjpdf; possible_duplicate:dc-odg6mr3gp5; possible_duplicate:dc-rfzhsmjvyb; possible_duplicate:dc-sxfopizgmh; possible_duplicate:dc-u4jupuzpsc |
| dc-awkcn6bdh2 | None | possible_duplicate:dc-525aj2ah7y |
| dc-e44ffno6ul | Project Ranier AWS Data Center | possible_duplicate:dc-4jibaakaip; possible_duplicate:dc-rhauukol6n |
| dc-euzlkpc4mb | Compass Data Center | possible_duplicate:dc-3if7oedzpx; possible_duplicate:dc-4dr3x4t4e3; possible_duplicate:dc-77dqu3fhau; possible_duplicate:dc-gibtufo3qc; possible_duplicate:dc-imkj52udwd; possible_duplicate:dc-m2bqrgjpdf; possible_duplicate:dc-odg6mr3gp5; possible_duplicate:dc-rfzhsmjvyb; possible_duplicate:dc-sxfopizgmh; possible_duplicate:dc-u4jupuzpsc |
| dc-f6suiv4ckd | Stream Chicago I | possible_duplicate:dc-rw6hk6g4hv |
| dc-gibtufo3qc | Compass Data Center | possible_duplicate:dc-3if7oedzpx; possible_duplicate:dc-4dr3x4t4e3; possible_duplicate:dc-77dqu3fhau; possible_duplicate:dc-euzlkpc4mb; possible_duplicate:dc-imkj52udwd; possible_duplicate:dc-m2bqrgjpdf; possible_duplicate:dc-odg6mr3gp5; possible_duplicate:dc-rfzhsmjvyb; possible_duplicate:dc-sxfopizgmh; possible_duplicate:dc-u4jupuzpsc |
| dc-gsmzyozjte | AWS IAD-500 and IAD-501 | possible_duplicate:dc-yf3efocfug |
| dc-imkj52udwd | Compass Data Center | possible_duplicate:dc-3if7oedzpx; possible_duplicate:dc-4dr3x4t4e3; possible_duplicate:dc-77dqu3fhau; possible_duplicate:dc-euzlkpc4mb; possible_duplicate:dc-gibtufo3qc; possible_duplicate:dc-m2bqrgjpdf; possible_duplicate:dc-odg6mr3gp5; possible_duplicate:dc-rfzhsmjvyb; possible_duplicate:dc-sxfopizgmh; possible_duplicate:dc-u4jupuzpsc |
| dc-jcbtgje6ri | Atlanta West | possible_duplicate:dc-r3ods6qazu |
| dc-m2bqrgjpdf | Compass Data Center | possible_duplicate:dc-3if7oedzpx; possible_duplicate:dc-4dr3x4t4e3; possible_duplicate:dc-77dqu3fhau; possible_duplicate:dc-euzlkpc4mb; possible_duplicate:dc-gibtufo3qc; possible_duplicate:dc-imkj52udwd; possible_duplicate:dc-odg6mr3gp5; possible_duplicate:dc-rfzhsmjvyb; possible_duplicate:dc-sxfopizgmh; possible_duplicate:dc-u4jupuzpsc |
| dc-odg6mr3gp5 | Compass Data Center | possible_duplicate:dc-3if7oedzpx; possible_duplicate:dc-4dr3x4t4e3; possible_duplicate:dc-77dqu3fhau; possible_duplicate:dc-euzlkpc4mb; possible_duplicate:dc-gibtufo3qc; possible_duplicate:dc-imkj52udwd; possible_duplicate:dc-m2bqrgjpdf; possible_duplicate:dc-rfzhsmjvyb; possible_duplicate:dc-sxfopizgmh; possible_duplicate:dc-u4jupuzpsc |
| dc-r3ods6qazu | None | possible_duplicate:dc-jcbtgje6ri |
| dc-r45fquqmwe | Fermi Matador | possible_duplicate:dc-ukgmgyscik |
| dc-rfzhsmjvyb | Compass Data Center | possible_duplicate:dc-3if7oedzpx; possible_duplicate:dc-4dr3x4t4e3; possible_duplicate:dc-77dqu3fhau; possible_duplicate:dc-euzlkpc4mb; possible_duplicate:dc-gibtufo3qc; possible_duplicate:dc-imkj52udwd; possible_duplicate:dc-m2bqrgjpdf; possible_duplicate:dc-odg6mr3gp5; possible_duplicate:dc-sxfopizgmh; possible_duplicate:dc-u4jupuzpsc |
| dc-rhauukol6n | None | possible_duplicate:dc-4jibaakaip; possible_duplicate:dc-e44ffno6ul |
| dc-rw6hk6g4hv | Stream Data Center | possible_duplicate:dc-f6suiv4ckd |
| dc-sxfopizgmh | Compass Data Center | possible_duplicate:dc-3if7oedzpx; possible_duplicate:dc-4dr3x4t4e3; possible_duplicate:dc-77dqu3fhau; possible_duplicate:dc-euzlkpc4mb; possible_duplicate:dc-gibtufo3qc; possible_duplicate:dc-imkj52udwd; possible_duplicate:dc-m2bqrgjpdf; possible_duplicate:dc-odg6mr3gp5; possible_duplicate:dc-rfzhsmjvyb; possible_duplicate:dc-u4jupuzpsc |
| dc-u4jupuzpsc | Compass Data Center | possible_duplicate:dc-3if7oedzpx; possible_duplicate:dc-4dr3x4t4e3; possible_duplicate:dc-77dqu3fhau; possible_duplicate:dc-euzlkpc4mb; possible_duplicate:dc-gibtufo3qc; possible_duplicate:dc-imkj52udwd; possible_duplicate:dc-m2bqrgjpdf; possible_duplicate:dc-odg6mr3gp5; possible_duplicate:dc-rfzhsmjvyb; possible_duplicate:dc-sxfopizgmh |
| dc-ukgmgyscik | Fermi Matador | possible_duplicate:dc-r45fquqmwe |
| dc-yf3efocfug | None | possible_duplicate:dc-gsmzyozjte |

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
| epoch:PORTS-Pike Technology Campus |  | no address in Epoch data; location not stated |
| epoch:Starbase |  | address could not be geocoded: 40193 TX 4, Starbase, TX 78521 |
| new:rock-forge-ga |  | incomplete research record: missing ['status'] |
| new:trident-aurora-co |  | incomplete research record: missing ['status', 'state'] |
| new:wildcat-ridge-pa |  | incomplete research record: missing ['status'] |
| pnnl:building/365941471 |  | outside the 50 states and DC (state PR); not mapped |
| pnnl:point/10014176940 | Microsoft | outside the 50 states and DC (state PR); not mapped |

## Rejected by the gate

| Target | Field | Value | URL | Reason |
|---|---|---|---|---|
| local:KY:mercer-county-moratorium | duration | one year | https://www.wkms.org/2026-08-12/a-kentucky-county-passes-a-data-center | source domain is not on the allowlist (check its terms, then add it) |
| local:AZ:pima-county-moratorium | exemption | pending_applications | https://www.kjzz.org/fronteras-desk/2026-09-23/pima-county-passes-120- | excerpt has no wording that supports exemption=pending_applications |
| new:delhi-township-mi | cost_disclosed_usd | 10000000000 | https://www.bridgemi.com/michigan-environment-watch/michigan-township- | number 10000000000 not found in excerpt |
| local:KY:mercer-county-moratorium | scope | Applications to construct new data cente | https://www.wkms.org/2026-08-12/a-kentucky-county-passes-a-data-center | source domain is not on the allowlist (check its terms, then add it) |
| local:KY:mercer-county-moratorium | policy_type | moratorium | https://www.wkms.org/2026-08-12/a-kentucky-county-passes-a-data-center | source domain is not on the allowlist (check its terms, then add it) |
| new:westfield-ma | name | Servistar Data Center | https://www.cityofwestfield.org/AgendaCenter/ViewFile/Minutes/_0618202 | excerpt not found on the source page |

## Waiting for human confirmation

| Target | Field | Value | URL |
|---|---|---|---|
| new:rock-forge-ga | zoning_path | rezoning | https://www.rockdalecitizen.com/news/business/rockforge-data-center-re |
| local:AZ:pima-county-moratorium | exemption | pending_applications | https://www.kjzz.org/fronteras-desk/2026-09-23/pima-county-passes-120- |
| new:wildcat-ridge-pa | status | stopped | https://www.wvia.org/news/local/2026-10-21/archbald-council-unanimousl |
| new:rock-forge-ga | county | Rockdale County | https://www.wsbtv.com/news/local/rockdale-county/neighbors-spend-hours |
| new:va-technology-park-va | prior_denial | Board of Supervisors denied the earlier  | https://www.winchesterstar.com/winchester_star/board-of-supervisors-de |
| local:CO:aurora-data-center-moratorium | end_date | 2027-09 | https://sentinelcolorado.com/metro/aurora-city-council-passes-data-cen |
| policy:OH:acton-conditional-moratorium-pledge | state | OH | https://www.wvxu.org/2026-07-27/democrat-running-for-ohio-governor-cal |
| local:GA:rockdale-county-data-center-moratorium | jurisdiction | Rockdale County | https://www.atlantanewsfirst.com/2026/05/13/rockdale-county-extends-ba |
| new:va-technology-park-va | officials_opposed | True | https://www.winchesterstar.com/winchester_star/planners-vote-down-clea |
| new:rock-forge-ga | name | Project Rock Forge | https://www.rockdalecitizen.com/news/rockdale-commissioners-deny-proje |
| policy:OH:acton-conditional-moratorium-pledge | policy_type | conditional_moratorium_pledged | https://www.wvxu.org/2026-07-27/democrat-running-for-ohio-governor-cal |
| policy:TX:hinojosa-moratorium-pledge | state | TX | https://www.datacenterdynamics.com/en/news/texas-governor-elect-gina-h |
| local:GA:rockdale-county-data-center-moratorium | policy_type | moratorium | https://www.rockdalecitizen.com/news/rockdale-extends-data-center-mora |
| new:trident-aurora-co | officials_opposed | True | https://www.coloradopolitics.com/2026/10/02/aurora-mayor-says-new-data |
| new:rock-forge-ga | status | stopped | https://www.rockdalecitizen.com/news/rockdale-commissioners-deny-proje |
| policy:TX:hinojosa-moratorium-pledge | policy_type | pledged_pause | https://www.datacenterdynamics.com/en/news/texas-governor-elect-gina-h |
| local:CO:aurora-data-center-moratorium | policy_type | moratorium | https://sentinelcolorado.com/metro/aurora-city-council-passes-data-cen |
| policy:GA:bottoms-pause-pledge | policy_type | pledged_pause | https://www.gpb.org/news/2026/12/09/gov-elect-keisha-lance-bottoms-pro |
| policy:OH:acton-conditional-moratorium-pledge | policy_type | conditional_moratorium_pledged | https://ohiocapitaljournal.com/2026/12/11/ohio-gov-mike-dewine-calls-s |
| new:wildcat-ridge-pa | status | stopped | https://www.wvia.org/news/local/2026-11-20/data-center-developer-appea |
| policy:GA:bottoms-pause-pledge | state | GA | https://www.gpb.org/news/2026/11/09/in-georgia-data-centers-may-be-get |
