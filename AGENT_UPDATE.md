# Research procedure

Standing instructions for any research run on this tracker: Phase 2 state coverage now, and the daily verified research run in Phase 4. The daily-run section (signals, stale records, digest) is added in Phase 4. Everything here already applies to it.

Run all commands from the repo root with the project's Python: `.venv\Scripts\python -m tracker ...` on Windows, or `.venv/bin/python -m tracker ...` elsewhere.

## 1. Data rules

These override everything else.

1. **Every fact traces to a source document**: its URL, publisher, publication date and retrieval date. Every non-empty field links to at least one source.
2. **Nothing is invented, inferred or filled from memory.**
   - Never fill a field from your own knowledge.
   - Never estimate a value no source states: no MW-to-dollar conversion and no guessed dates.
   - Never place a project at a town's center without marking it approximate. The pipeline does the marking when you give a town or county instead of a street address.
   - Unknown values stay empty; the site shows "Not disclosed".
3. **Disclosed vs. estimated.**
   - Costs announced by developers, companies or governments are disclosed.
   - Third-party estimates are not research facts here.
   - Record the cost basis: whole campus or one phase, the period, and what the figure covers, as the source says it.
4. **Conflicting sources.**
   - Propose every value you find, each with its own source. The pipeline keeps them all and shows the most authoritative one with a "sources differ" note.
   - Example: Westfield, MA appears as $3B in some outlets and $4B in another.
5. **Respect publishers' rules.**
   - Follow robots.txt and terms of use, and rate-limit every request.
   - Never get around a paywall, login or CAPTCHA.
   - Never scrape a commercial database whose terms forbid it.
6. **Copyright.**
   - Store only metadata plus a verbatim evidence excerpt under 30 words.
   - The site shows paraphrased facts with links; any quote shown is under 15 words.
   - Never copy article text beyond the excerpt.
7. **Licenses.** No data licensed for non-commercial use only; this is a commercial firm.
8. **Banned sources:**
   - AI-written or auto-generated summary sites and content farms (go to the underlying minutes, agenda or video instead);
   - anonymous social media;
   - Wikipedia as the only source for a fact;
   - unattributed aggregators.
9. **Excluded sources: never used, not even as a lead list:**
   - FracTracker, Cleanview, Programs.com;
   - 451 Research, Industrial Info, datacentermap.com, Baxtel;
   - anything else under `excluded` in `config/sources_allowlist.yaml`.
10. **Never delete or merge records.** That is human-only. If two records look like the same project, say so in your report.

## 2. Tools

| Command | What it does |
|---|---|
| `python -m tracker records --state TX [--status planned,under_construction] [--query "words"] [--near lat,lon,km] [--held]` | Existing records. Always look here before creating a record. |
| `python -m tracker fetch URL [--grep REGEX] [--links [REGEX]] [--offset N] [--max-chars N]` | The **only** way to read a web page. `--links` lists the page's links (for agenda and document indexes). It applies the allowlist, terms findings and robots.txt (including rules for Anthropic's crawlers) on every redirect, and it rate-limits. If it refuses, do not try another way. |
| `python -m tracker fetch --terms URL` | Reads the terms or legal page of a domain not yet checked. |
| `python -m tracker terms DOMAIN --publisher NAME --tier 1\|3 --kind ... --access allowed\|barred\|unknown --terms-url URL --evidence "..."` | Records a terms check. It also checks robots.txt. If robots.txt disallows us, the domain is recorded as barred. |
| `python -m tracker propose FILE --no-fetch` | Dry run of the verification gate: format and value checks, and where each new record will be placed. Nothing is fetched or stored. Rows: FORMAT-OK, HUMAN (will need a person), FAIL. |
| `python -m tracker propose FILE --verify-only` | Full preview: everything the gate checks, including that each excerpt is on the page (as `fetch` read it). Nothing is stored. Run it before you finish. |

Research runs never use other web fetchers or browsers to read pages. Search engines are fine for **finding** pages (titles and snippets only); read the page itself through `fetch`.

## 3. Finding candidates

- **Existing records:** `records --state XX --status planned,under_construction`, plus records held back for lack of a location (`--held`). Epoch AI sites with no address are good candidates.
- **Web search** for the state's data center rezonings, site plans, air permits, incentive announcements and groundbreakings.
- **Government sources (Tier 1, preferred):**
  - county and city agendas, minutes and staff reports;
  - state environmental permits (Virginia DEQ and Texas TCEQ air permits for backup generators);
  - governors' and state economic-development press releases;
  - utility commission filings, ERCOT and other grid-operator documents;
  - company press releases and SEC filings.
- **News (Tier 3)** from publishers whose terms allow automated access.
- **Lead-only sites** may be read through `fetch` to find candidates but are never cited. Currently that is Data Center Fights; Data Center Watch has no published terms and is not fetched.
- **GDELT DOC API** (`https://api.gdeltproject.org/api/v2/doc/doc?query=...&mode=artlist&format=json&maxrecords=50`) finds news articles; it is never cited.

## 4. Checking a new publisher's terms

When `fetch` refuses a domain as unlisted or unknown:

1. Find its terms of use page; it is usually linked in the footer as "Terms", "Terms of Use" or "Legal". Read it with `fetch --terms URL`.
2. Look for clauses on robots, spiders, scraping, data mining, automated access or collection, AI or machine-learning use, and "personal, non-commercial use only".
3. Record the result with `terms`:
   - `--access barred` if any such clause bars our use. A "personal, non-commercial use only" restriction on the content counts as barred.
   - `--access allowed` only if you read the terms and found no such bar.
   - `--access unknown` if you could not find or read the terms.
   - Put the relevant wording (under 30 words) or "no clause on automated access found" in `--evidence`.
4. Tiers:
   - **Tier 1**: government bodies; the company's own press releases about its own project; utilities and grid operators about their own filings.
   - **Tier 3**: established news organizations with named editors (local papers, public radio, TV news, AP, Reuters, trade press).
   - **Never add** blogs, aggregators, AI-written sites, press-release redistribution sites, or anything whose authorship is unclear.

A recorded finding lets `fetch` read the domain during research. Facts from it take effect only after a person reviews the finding and moves it into `config/sources_allowlist.yaml`.

## 5. Writing proposals

Write one JSON file:

```json
{"changes": [
  {"target": "new:tx-example-campus", "field": "name", "value": "Example Campus",
   "url": "https://...", "publisher": "Example County", "title": "Planning Commission minutes",
   "pub_date": "2026-11-03", "evidence_excerpt": "verbatim words copied from the fetch output",
   "notes": "optional: anything a reviewer should know"}
]}
```

**Target:**
- an existing record's id (`dc-xxxxxxxxxx`, from `records`);
- or `new:<st>-<short-slug>` for a project not in the tracker, for example `new:tx-stargate-milam`. Use the same key for every fact about that project.
- Before creating a new record, search `records` by name, company, town and `--near` the location. An existing record within a few km with the same company is almost always the same project: target it.

**A new record needs** status, state and a location. The location is one of:
- `address`, with a street number;
- `municipality`;
- `county`.

Each of these needs its own excerpt. Add a name if any source gives one.

**Excerpt:**
- copied verbatim from the `fetch` output, under 30 words;
- it must contain the value: every number and date, and names spelled as in the value;
- the gate re-fetches the page and rejects excerpts it cannot find. Paywalled text never counts.

**Fields:**

| Field | Value |
|---|---|
| `name`, `aliases`, `developer`, `operator`, `owner`, `end_user` | as the source writes them. `end_user` only when a source states it. |
| `address`, `municipality`, `county`, `state` | `state` is the USPS code, and the excerpt must name the state. `county` as written ("Milam County"). |
| `status` | `planned`: announced, proposed or approved, with no construction yet. `under_construction`: the source says physical work for the project has started (clearing, grading, excavation, foundations or building). A permit to grade, or a ceremonial groundbreaking with no work stated, is still planned; record it in `stage` or `status_detail`. `operating`. `stopped`: denied, withdrawn or cancelled. The excerpt must contain wording that supports the status. Stopped needs a Tier 1 source or two independent Tier 3 sources. |
| `stage` | `announced`, `application_filed`, `approved`, `permits_issued`, `site_work`, `vertical`, `energized` |
| `status_detail` | a short phrase (a few words) as the source puts it, e.g. "rezoning approved" |
| `cost_disclosed_usd` | a number in dollars (`4000000000`). Only a figure the developer, company or a government announced. Needs Tier 1 or two independent Tier 3 sources. Add `cost_basis` (e.g. "whole campus, two phases, per county agreement") and `cost_announced_date` when stated. |
| `mw_it`, `mw_facility` | a number in MW. GW is converted (1 GW = 1000). Use `mw_facility` unless the source says IT load. Add `mw_basis` when the source qualifies it. |
| `sq_ft`, `acres`, `buildings` | numbers as stated |
| `announced_date`, `application_date`, `approval_date`, `construction_start_date`, `construction_end_date` | `YYYY-MM-DD`, `YYYY-MM` or `YYYY`, at the precision the source states. Never add a day or month the source does not give. If the source gives it as planned or expected, add `"expected": true`. The excerpt then needs forward-looking wording, and a future date must be expected. |
| `decision_date` | for stopped projects: the date of the denial, withdrawal or cancellation |
| `zoning_path` | `by_right`, `rezoning`, `conditional_use`, `annexation` |
| `site_control` | `owned`, `under_contract` |
| `utility`, `iso_rto`, `interconnection_status`, `energization_status` | as stated |
| `permits` | an object: `{"type": "air permit", "agency": "Texas Commission on Environmental Quality", "status": "issued", "date": "2026-05-02"}` |
| `opposition_groups`, `litigation`, `officials_opposed` | named groups; a lawsuit as described; `true` when the source says officials voted or spoke against it |

Then run `propose FILE --no-fetch`, then `propose FILE --verify-only`, and fix every FAIL. Do not run `propose` without one of these flags; the coordinator runs the real gate.

The gate reads numbers written as digits or words ("$3 billion", "three billion", "1-gigawatt"). It reads dates in the forms "October 27, 2026", "Oct. 27", "10/27/2026", "10-27-2026", "2026-10-27" and "27th day of October, 2026". `pub_date` is the date the document itself states (publication, posting, registration or signing). It may be `YYYY-MM` or `YYYY` when the document gives no day. If the document states no date, use null. Never use the day or month you read it, or a date taken from the URL path (for example `/uploads/2026/07/`).

## 6. Report

End with:
- how many projects you found and how many you sourced;
- candidates you could not source and why (the only sources were barred, a paywall, no citable document);
- domains you checked, with their result;
- possible duplicates among existing records.

## 7. Daily run (Phase 4)

Added in Phase 4: pull the repo; work through open signals, "Possible stop" flags and stale records; submit changes with `propose`; run the tests; commit, push and post the digest.
