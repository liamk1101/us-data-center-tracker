# Sources

Every source the tracker uses, its tier, its license, and how we may access it. The audit below was done on **2026-12-14** (Phase 0) by reading each source's own license, terms and robots.txt pages. Re-check a source's terms before changing how we access it, and at least once a year.

The machine-readable version of this list is [`config/sources_allowlist.yaml`](../config/sources_allowlist.yaml). The verification gate and the tests read that file; this page explains it.

## Rules that apply to every source

- A fact is always cited to the document that states it. Discovery tools (GDELT, page-change alerts, lead-only trackers) only *find* documents.
- We follow robots.txt and terms of service, rate-limit every request, and send a descriptive User-Agent with a contact address (`config/contact.yaml`).
- We never get around a paywall, login or CAPTCHA, and never scrape a site whose terms forbid it.
- We store only metadata (URL, title, publisher, dates) and an evidence excerpt under 30 words. The site shows paraphrased facts with links; any quote shown is under 15 words.
- No data licensed for non-commercial use only. We are a commercial firm.
- **Automated access.** Each domain in the allowlist carries an `automated_access` flag. Where a publisher's terms bar robots, scraping or automated collection, neither the daily job nor the verification gate fetches its pages (see "Publishers that bar automated access" below).

## Tier 1: primary and official

| Source | License / terms | Commercial use | Access method | Refresh | Notes |
|---|---|---|---|---|---|
| County and municipal agendas, minutes, staff reports, zoning decisions, ordinances | Public records; terms vary by site | Yes (public records) | Watchlisted pages, hashed for changes; documents fetched individually | Daily change check | Check each site's robots.txt when it is added to `config/watchlist.yaml`. |
| State environmental permits (e.g., Virginia DEQ, Texas TCEQ) | Public records | Yes | Agency search pages and permit documents | Per watchlist | Added state by state in Phase 2. |
| ERCOT news releases and large-load documents (ercot.com) | Site terms (last updated 2023-07-20): public content may be reproduced and redistributed if not modified; raw data may be used in compilations and analyses | Not addressed; reuse permitted as above | HTML and PDF. No RSS feed, so the news-release and large-load pages are watched for changes. robots.txt allows `/news/` and `/files/`, disallows `/content/news` and `/meetings` | Daily change check | ERCOT name and logo need written permission; we use neither. The Dec 10, 2026 release and both reports (Data Center State and Community Impact Report; Batch Zero eligibility report) are confirmed at ercot.com. |
| State utility commission filings; other ISO/RTO reports | Public records | Yes | Watchlisted pages | Daily change check | Added per state in Phases 2 and 3. PJM (pjm.com): its legal notice has no clause on automated access, and robots.txt blocks only admin paths (checked 2026-12-14). |
| Governors' executive orders and press releases; legislature bill pages | Public records | Yes | Watchlisted pages | Daily change check | Feeds the state policy layer (Phase 3). |
| Company press releases and investor materials | Publisher copyright | Cite by link with paraphrase | Fetched individually | As found | Disclosed costs come from here. |
| SEC EDGAR (sec.gov, data.sec.gov) | Public information; may be copied or further distributed | Yes | `data.sec.gov` JSON APIs: no key; **10 requests/second** maximum across all machines; User-Agent must name the company and an admin contact email | Real time (APIs); nightly bulk files | The SEC bars automated tools from crawling sec.gov. EDGAR **full-text search has no documented API**, so automated jobs do not use it. SEC and EDGAR names and logos are trademarks. |
| US Census Bureau, Value of Construction Put in Place (C30) | US government work, public domain | Yes | XLSX download (`privsatime.xlsx`, "Private SA" table), which has its own **"Data center"** column (seasonally adjusted annual rate, millions of dollars) | Monthly, 10:00 a.m. ET (e.g., November data on Jan 4, 2027) | The Census **API now requires a key for all queries**, so we use the spreadsheet download instead. Must not imply Census endorsement. National context chip only. |
| US Census cartographic boundary files | Public domain | Yes | ZIP download: `cb_2025_us_state_20m`, `cb_2025_us_state_5m`, `cb_2025_us_county_20m`, `cb_2025_us_county_5m` | Annual vintage (2025 is the latest) | Converted to TopoJSON for the map. |
| EIA (eia.gov), incl. the future Form EIA-872 | US government publications are public domain; acknowledgment with publication date requested | Yes (EIA-produced material) | Not yet available | n/a | **EIA-872 (Data Center Energy Consumption Survey) is still a proposal.** Its 60-day Federal Register notice is dated Nov 27, 2026; comments are due **Jan 26, 2027**. It would cover facilities with IT design capacity of 1 MW or more. On the watchlist. |
| **US Census Geocoder and 2025 Gazetteer** (places and county subdivisions) | Public domain (US Government work) | Yes; Census asks for no implied endorsement | Geocoder at `geocoding.geo.census.gov` (no key, single-address requests, rate-limited); Gazetteer zips from `www2.census.gov` | Geocoder: current benchmark. Gazetteer: annual | Street addresses get precision `street`. Town fallbacks use the Gazetteer internal point and are marked approximate. Results are cached in `data/sources/census_geocoder/cache.json`. |

## Tier 2: open research datasets

| Source | License | Commercial use | Access method | Refresh | Notes |
|---|---|---|---|---|---|
| **PNNL IM3 Open Source Data Center Atlas** | ODbL 1.0 | Yes, under ODbL (share-alike applies to derived databases we publish) | Current version **v2026.11.02**, published 2026-11-02, **DOI 10.57931/17054299** (MSD-LIVE record `qxpk8-yae09`). GeoPackage (layers `point`, `building`, `campus`) and CSV, WGS84. The public records API (`data.msdlive.org/api/records/...`) needs no key; the **command-line download needs an MSD-LIVE login**, while the web file browser downloads anonymously | Versioned releases, no fixed schedule | The DOI 10.57931/2550666 is the superseded June 2025 v1. New versions may drop locations that earlier versions had. **Plan:** the daily job checks the records API for a new version and flags it in the digest; the package itself is downloaded by hand. Cite: Mongird, Vernon, Burleyson, Akdemir & Rice (2026), IM3 Open Source Data Center Atlas, doi:10.57931/17054299. |
| **OpenStreetMap** data | ODbL 1.0 | Yes, with credit to OpenStreetMap and its contributors | **Geofabrik per-state extracts** (`download.geofabrik.de/north-america/us/<state>-latest.osm.pbf`): free, no key or login, no usage limits stated; filtered for data-center tags with osmium | Weekly (Geofabrik updates daily) | Full US extract is 11.5 GB; states range from about 21 MB (Delaware) to about 700 MB (Texas), so the job processes one state at a time. Use only the public server, never `osm-internal`. |
| OpenStreetMap via the **main Overpass API** (overpass-api.de) | Server usage policy | **No.** The OSM wiki says the server is for the OSM community and that commercial apps are against its usage policy | Not used | n/a | Replaced by Geofabrik extracts. Alternative if ever needed: `overpass.private.coffee`, whose terms allow commercial use (donation-funded; can be terminated at any time). |
| **Epoch AI**, AI data centers dataset | CC BY 4.0 | Yes, with attribution | CSV at `epoch.ai/data/data_centers/data_centers.csv` (no key); bundle at `.../data_centers.zip`; timelines CSV alongside. robots.txt does not disallow `/data/` | Updated frequently (main CSV dated 2026-12-14) | Covers about 101 large AI sites worldwide, not a full inventory. Its cost column, "Current total capital cost (2025 USD billions)", is **calculated from IT power**, so it is stored only as `cost_estimate_usd` with `cost_estimate_by = "Epoch AI"` and never counted as disclosed. Epoch's own underlying sources carry their own terms. Attribution: "Epoch AI, 'AI data centers'. Published online at epoch.ai." |

## Discovery tools (find documents; never cited for a fact)

| Source | License / terms | Commercial use | Access method | Notes |
|---|---|---|---|---|
| **GDELT 2.1 article index** (Global Knowledge Graph files) | Unlimited and unrestricted use, including commercial, without fee | Yes | Static files at `data.gdeltproject.org/gdeltv2/<timestamp>.gkg.csv.zip`, one every 15 minutes, no key. The last 48 hours (192 files, about 4 MB each) are read daily for headlines about data centers. | **Any use must cite the GDELT Project with a link to gdeltproject.org** (footer and this page). This is our main news-discovery channel. It replaces the DOC 2.0 search API named in the original plan: in tests on 2026-12-15 that API refused most requests even at 15-second spacing ("limit requests to one every 5 seconds") and returned only a sample. |
| Publisher RSS feeds | Per publisher | Per publisher | Only for publishers whose terms allow automated access | Five feeds: Bridge Michigan, Michigan Public (two), WVIA, and the Governor of Georgia. Most outlets bar it (below). |
| Government page-change detection | Public records | Yes | Compare the links and data center passages on watchlisted pages with the last run | 68 pages in `config/watchlist.yaml`. |

## Tier 3: reputable journalism

Local newspapers, public radio, AP, Reuters, Bloomberg and trade press may be cited for facts by link, with paraphrase. A status change to Stopped needs a Tier 1 source or two independent Tier 3 sources.

### Publishers that bar automated access

| Publisher | Terms checked | Finding | Consequence |
|---|---|---|---|
| Utility Dive (Informa TechTarget terms, revised 2026-10-20) | Footer "Terms of use" | Bars "data mining, robots or similar data gathering" methods. Has an RSS feed, but the terms make no exception for it. | No RSS polling and no automated fetch. Cite by link only. |
| Data Center Frontier (Endeavor Business Media terms) | Endeavor legal center | Bars robots, scripts and automated collection; says the site is for non-commercial use. | No automated fetch. Cite by link only; prefer another source for the same fact where one exists. |
| Data Center Dynamics | datacenterdynamics.com/en/terms-and-conditions | Bars copying or distributing site material for commercial use without written consent. No automated-access clause found. No RSS feed found. | Cite by link with paraphrase. No copying. |

### Outlets and local sites checked during the Appendix A research (2026-12-14)

Full list with evidence in `config/sources_allowlist.yaml`.

- **Allowed (Tier 3):** Bridge Michigan, Michigan Public and WVIA. No bar on automated access was found in their published policies, and robots.txt allows. Bridge and WVIA publish no formal terms of service, so this is a judgment call that can be reversed.
- **Allowed (Tier 1, local government and project parties):**
  - City of Westfield, MA (cityofwestfield.org; AgendaCenter only, Crawl-delay 10)
  - Frederick County, VA agenda portal (fcva.granicusideas.com)
  - Lansing Economic Area Partnership press releases (purelansing.com), as a project party
- **Barred:**
  - publishers whose terms bar robots or AI tools: Denver7, WILX, GBH, Newsweek, Boston Globe and boston.com, Audacy
  - Michigan Advance: robots.txt blocks Anthropic's crawlers
  - WSB-TV: personal, non-commercial use only
  - Rockdale County, GA (robots.txt blocks Anthropic's crawlers site-wide)
  - fcva.granicus.com and cms2.revize.com (robots.txt disallows all)
- **Unknown (treated as barred):** WKAR, Rockdale Citizen, Winchester Star, Axios, Colorado Politics, Allegheny Front, WAMC, The Reminder, Sentinel Colorado, Colorado Sun, KUNC, Virginia Business, WWLP, Atlanta News First, fcva.us and Aurora's Legistar (both refuse automated requests).

### Publishers checked in Phase 2 research (2026-12-14)

Each finding, with the wording relied on, is kept in `review/terms/<domain>.json` and in `config/sources_allowlist.yaml`. Facts from unknown or barred publishers are applied only after a person confirms them, or when a fetchable second source supports them.

- **Allowed (Tier 1: government, grid operators and project parties)** (8). Tier 1: City of Sidney, Ohio (sidneyoh.com); City of Union, Ohio (unionoh.org); City of Washington Court House, Ohio (cityofwch.com); Effingham County, Georgia (effinghamcounty.org); Google (blog.google); Google (datacenters.google); Loudoun County, Virginia (pub-loudoun.escribemeetings.com); PJM Interconnection (pjm.com).
- **Unknown, treated as barred (terms missing, unreadable or blocked to automated requests)** (37). Tier 1: Amazon (aboutamazon.com); Choose Clinton County (chooseclintoncountyoh.org); City of New Albany, Ohio (newalbanyohio.org); Cologix (cologix.com); Compass Datacenters (compassdatacenters.com); CoreWeave (coreweave.com); Crusoe (crusoe.ai); CyrusOne (cyrusone.com); EdgeConneX (edgeconnex.com); Georgia Power (georgiapower.com); Gregg Township, Union County, PA (greggtwp.org); Indiana County Office of Planning and Development (icopd.org); Middlesex Township, Cumberland County, PA (middlesextwp.com); Nebius (nebius.com); Newport Township, Luzerne County, PA (newporttownship.org); QTS Data Centers (qtsdatacenters.com); Salem Township, Luzerne County, PA (salemtwp.org); Spalding County, Georgia (spaldingcounty.com); Stafford County Economic Development (gostaffordva.com); Upper Burrell Township, Westmoreland County, PA (upperburrelltwp.com); Vantage Data Centers (vantage-dc.com); Virginia Economic Development Partnership (vedp.org). Tier 3: Arizona Luminaria (azluminaria.org); Arizona Public Media (azpm.org); Cardinal News (cardinalnews.org); E&E News (eenews.net); Fredericksburg Free Press (fredericksburgfreepress.com); Jacksboro Herald-Gazette (jacksboronewspapers.com); KJZZ (kjzz.org); KTAR News (ktar.com); People's Defender (peoplesdefender.com); Spotlight PA (spotlightpa.org); Texas Public Radio (tpr.org); The Washington Times (washingtontimes.com); TribLive (triblive.com); WOSU Public Media (wosu.org); WVXU (wvxu.org).
- **Barred by robots.txt (it disallows our user agent or Anthropic's crawlers)** (42). Tier 1: Bastrop County, TX (bastropco.civicweb.net); Cipher Digital (cipherdigital.com); Destiny Agenda hosting (destinyhosted.com); Destiny Agenda hosting (public.destinyhosted.com); Guadalupe County, TX (guadalupe.granicus.com); Loudoun County (loudoun.granicus.com); Prince William County, Virginia (eservice.pwcgov.org); Prince William County, Virginia (pwcgov.org); South Whitehall Township, Lehigh County, PA (southwhitehall.com); Stafford County, Virginia (staffordcova.portal.civicclerk.com). Tier 3: Arizona's Family (azfamily.com); Bisnow (bisnow.com); Dayton Daily News (daytondailynews.com); FFXnow (ffxnow.com); Fauquier Times (fauquier.com); Georgia Public Broadcasting (gpb.org); Georgia Recorder (georgiarecorder.com); Houston Public Media (houstonpublicmedia.org); InsideNoVa (insidenova.com); KERA News (keranews.org); KOLD News 13 (kold.com); KUT (kut.org); Local 12 WKRC (local12.com); Loudoun Now (loudounnow.com); Loudoun Times-Mirror (loudountimes.com); Northern Virginia Magazine (northernvirginiamag.com); Ohio Capital Journal (ohiocapitaljournal.com); Patch (patch.com); Prince William Times (princewilliamtimes.com); Richmond BizSense (richmondbizsense.com); The Atlanta Journal-Constitution (ajc.com); The Augusta Press (theaugustapress.com); The Columbus Dispatch (dispatch.com); The Newnan Times-Herald (times-herald.com); VPM (vpm.org); Virginia Lawyers Weekly (valawyersweekly.com); Virginia Mercury (virginiamercury.com); WABE (wabe.org); WHYY (whyy.org); WJLA 7News (wjla.com); WRDW News 12 (wrdw.com); WTOP News (wtop.com).
- **Barred by terms (robots, scraping, or personal and non-commercial use only)** (15). Tier 1: Aligned Data Centers (aligneddc.com); IREN (iren.com); JobsOhio (jobsohio.com); OpenAI (openai.com); Peterson Cos. (petersoncos.com); Tract (tract.com). Tier 3: Community Impact (communityimpact.com); Independent Newsmedia Inc. (yourvalley.net); Potomac Local News (potomaclocal.com); San Antonio Report (sanantonioreport.org); Signal Ohio (signalohio.org); The Current (thecurrentga.org); The Texas Tribune (texastribune.org); WCPO 9 (wcpo.com); WHRO Public Media (whro.org).

### Publishers checked in Phase 3 research (2026-12-14 and 2026-12-15)

State policies and local restrictions come almost entirely from government sites (`.gov`, and the reserved state and locality forms of `.us`).

- **Allowed (Tier 1):** City of Aurora, Colorado (auroragov.org); Town of Front Royal, Virginia (frontroyalva.com); Fayette County, Ohio (fayette-co-oh.com).
- **Unknown, treated as barred:** City of Covington, Georgia (cityofcovington.org); Record-Herald (recordherald.com).
- **Barred by robots.txt:** WFMJ (wfmj.com); Covington News (covnews.com); Fort Worth Report (fortworthreport.org); Ideastream (ideastream.org).
- **Barred by terms (personal, non-commercial use only):** Village of Lordstown, Ohio (lordstown.com); The Vindicator (vindy.com); Tribune Chronicle (tribtoday.com).

### Publishers checked for Phase 4 (2026-12-15)

Checked for news feeds. None allows automated reading, so their articles are never opened; their headlines can appear as signals through GDELT.

- **Barred by robots.txt:** WESA, WHYY, WAMU, Texas Standard, Ideastream, Pennsylvania Capital-Star, KOSU, WUNC.
- **Barred by terms (personal, non-commercial use only):** WITF, WDET, WFAE, Grist.
- **Unknown, treated as barred (no terms found, or unreadable):** Inside Climate News, Canary Media, WFYI, PublicSource, Planet Detroit, Cronkite News, WYSO, Carolina Public Press, Capitol Beat, Texas Observer, WVTF; and Nesquehoning Borough, PA (Tier 1).

**Headlines are not citations.** `config/news_outlets.yaml` lists news organizations whose headlines may be shown as unverified signals. Being on it does not let the tracker cite the outlet or read its articles.

### Government pages that cannot be watched (checked 2026-12-15)

The research run covers these by hand.

- **robots.txt refuses:** the governors of Texas, Michigan, Washington and Maine; the Michigan Public Service Commission; the Virginia State Corporation Commission; NYSERDA; Abilene, Hutto, San Antonio and Round Rock, TX; Prince William County and Frederick County, VA; Rockdale and Newton counties and Douglasville, GA; Warren County, OH; South Whitehall, PA.
- **Terms refuse:** Lordstown, OH.
- **Terms not found or not readable:** many town sites on `.com` and `.org` addresses, listed as `unknown` in the allowlist or not listed at all.
- **No list that can be read (JavaScript, vendor portals or errors):** the governors of Virginia (executive actions are watched), Ohio, California, Florida, Illinois, Kentucky, Louisiana, Minnesota and New Jersey; the Ohio and Pennsylvania utility commissions; Fort Worth, Houston, Oklahoma City, Tarrant County, Cook County, Phoenix; Chesterfield, Louisa, Stafford and Goochland counties, VA; Fulton, Columbia and Troup counties and Augusta, GA; and most small towns.

**`.us` addresses.** Until Phase 3 any `.us` address counted as government, although anyone can register one. Now only the reserved forms do (`state.oh.us`, `co.<county>.tx.us`, `<locality>.va.us`), plus county sites listed by name. No published fact relied on a private `.us` site.

**Robots rules for AI crawlers.** Because this pipeline is AI-assisted, its robots.txt check also honors rules a site sets for Anthropic's crawlers (ClaudeBot, anthropic-ai, Claude-Web), as well as Crawl-delay.

For any publisher flagged `automated_access: barred`, the verification gate does not re-fetch the page. A fact from such a page is applied only after a person confirms it through `python -m tracker review`, or when a source the gate may fetch also supports it. (Decided 2026-12-14.) The same rule applies to any domain whose `automated_access` is still `unknown`.

## Lead-only (find stories; never cite)

| Source | Who runs it | Terms | Verdict |
|---|---|---|---|
| Data Center Fights (datacenterfights.com) | Independent tracker; operator not named | Compiled data and original text are CC BY 4.0 with credit to "Data Center Fights, datacenterfights.com" (terms dated 2026-11-22) | **OK as lead-only.** Credit if any of its data or text is ever reused. `.org` does not resolve. robots.txt allows all agents (checked 2026-12-14), so research runs may read it through `python -m tracker fetch` to find candidates; it is never cited. |
| Data Center Watch (datacenterwatch.org) | 10a Labs | No terms, license or reuse statement published | **Unclear.** Manual reading for leads only; no automated pulls; never cited. |
| Ballotpedia (ballotpedia.org) | Not checked | Text licensed under the GNU Free Documentation License (commercial use allowed, share-alike, attribution by link) | **Lead-only by default.** Use it to find ballot measures, then cite county election results and ordinance text (Tier 1). The one exception: a ballot result with no Tier 1 record online may be cited to Ballotpedia by link. Never copy its text. |

## Excluded: do not use, including as a lead list

| Source | Why |
|---|---|
| **Programs.com** cancelled-project tracker | Moved here in Phase 0. Its terms (Backlinko LLC) allow viewing for "personal, non-commercial use only" and bar bots, spiders and scrapers. |
| FracTracker Alliance | Dataset licensed for non-commercial use only; site terms bar commercial exploitation. Reconsider only with written permission. |
| Cleanview | Paid; not purchased. |
| 451 Research, Industrial Info, datacentermap.com, Baxtel | Paid or reuse-restricted databases. |
| overpass-api.de (main public Overpass instance) | Usage policy excludes commercial apps (data itself is fine via Geofabrik). |

## Banned source types

Auto-generated or AI-written summary sites and content farms; anonymous social media; Wikipedia as the only source for a fact; unattributed aggregator pages.

## Required attributions (site footer and data downloads)

- "Contains information from OpenStreetMap and the PNNL IM3 Open Source Data Center Atlas, available under the ODbL." Link "OpenStreetMap" to openstreetmap.org/copyright and include the ODbL text or a link to it in `DATA_LICENSE`.
- "Epoch AI, AI data centers dataset" (CC BY 4.0), linked to epoch.ai/data/ai-data-centers.
- "News discovery by the GDELT Project," linked to gdeltproject.org.
- EIA and Census data credited with publication date; no implied endorsement.

## Open items

- More feeds: clear each publisher's terms before adding one.
- Data Center Watch: ask 10a Labs (info@datacenterwatch.org) for terms if we ever want more than manual reading.
