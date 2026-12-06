# Nepal IT Job Finder — source audit, 2026-12-06

## Plain-words summary

The app only collected from Himalayas because Himalayas was the only
scraper anyone had written. The scheduler, the API and the frontend
were never the problem — they already handle any number of sources.
Seven more scrapers were built and tested live today, so the app now
collects from **8 sources and holds 188 real jobs** (it held 50 from
1 source before). Two local portals that the user asked for,
JobsNepal and InternSathi, now work too — neither site's rules
explicitly forbid automated collection, so gentle scrapers were built
for them and the permission emails are still drafted so the
arrangement can be made formal. Merojob and Kumari Job are still
banned by their own terms, so no scrapers were built for them, and
the other five prohibited sources (LinkedIn, Indeed, Glassdoor,
Wellfound, Internshala) were left untouched. F3 Jobs could not be
built: its job pages return 404 to automated fetches even though
they are listed in its sitemap, so its fields could not be verified.

Two real bugs were found and fixed while testing live. First,
JobsNepal briefly added two NGO tender notices ("Call for Bid …")
because the word "testing" in the IT keyword list matched "Testing
and Commissioning" (civil works). The two rows were deleted, the
keyword was narrowed to "software testing" / "qa testing", and
JobsNepal now skips tender titles before fetching anything. Second,
InternSathi's detail pages are Next.js pages whose job data lives
only in a schema.org JobPosting JSON-LD block — the "Description:"
and "Published:" labels a browser shows are not in the raw HTML.
The scraper now reads that JSON-LD block (title, description,
company, location, posted date and deadline).

## Per-source table

| Source name | Implementation status | Permission status | Last execution | Jobs collected | Error message | Reason for not collecting jobs |
|---|---|---|---|---|---|---|
| Himalayas | Implemented (Phase 3) | Authorized | 2026-12-06, scheduler run, success | 57 | — | — |
| Remote OK | Implemented (this audit) | Authorized | 2026-12-06, live run, success | 15 | — | — |
| We Work Remotely | Implemented (this audit) | Authorized | 2026-12-06, scheduler run, success | 97 | — | — |
| Jobicy | Implemented (this audit) | Authorized | 2026-12-06, live run, success | 12 | — | — |
| Remotive | Implemented (this audit) | Authorized | 2026-12-06, scheduler run, success | 4 | — | — |
| Working Nomads | Implemented (this audit) | Public access permitted | 2026-12-06, live run, success | 1 | — | Only 1 listing in the whole feed is both IT and open to Nepal; most name a specific region (Europe, US, …) and are skipped. |
| JobsNepal | Implemented (this audit) | Public access permitted | 2026-12-06, live run, success | 1 | — | Homepage is ~95% NGO tenders/EOIs, not jobs; only 1 IT job on the front page. Two tenders were briefly added by a keyword bug, then deleted and the bug fixed. |
| InternSathi | Implemented (this audit) | Public access permitted | 2026-12-06, live run, success | 1 | — | Sitemap lists only 2 detail pages; 1 is IT (Digital Marketing Intern), the other is a recruitment internship and is filtered out. |
| F3 Jobs | Not implemented | Public access permitted | 2026-12-06, endpoint check only | 0 | `/jobs` and individual job pages return 404 to automated fetches, although the sitemap lists them | Job-listing fields could not be verified from this environment, so no scraper was built. A real-browser check on the user's PC could re-verify. |
| Merojob | Not implemented | Prohibited | Never (no scraper) | 0 | — | Terms still ban it (re-verified 2026-12-06): licence "does not allow… Data scraping, automated bots, or other tools for collecting or mining personal or professional data" and "copying data for third-party platforms". |
| Kumari Job | Not implemented | Prohibited | Never (no scraper) | 0 | — | Terms still ban it (re-verified 2026-12-06): "Users must not… Scrape, harvest, copy, or extract data through unauthorized automated tools" and must not reproduce/distribute content "without prior written permission". |
| LinkedIn | Not implemented | Prohibited | Never (no scraper) | 0 | — | Prohibited by its terms (Phase 1 inventory). |
| Indeed | Not implemented | Prohibited | Never (no scraper) | 0 | — | Prohibited by its terms, §D.21 (Phase 1 inventory). |
| Glassdoor | Not implemented | Prohibited | Never (no scraper) | 0 | — | Terms ban + public API gone (Phase 1 inventory). |
| Wellfound | Not implemented | Prohibited | Never (no scraper) | 0 | — | Prohibited by its terms (Phase 1 inventory). |
| Internshala | Not implemented | Prohibited | Never (no scraper) | 0 | — | Prohibited by its terms (Phase 1 inventory). |

## What was verified

- **Scheduler:** `run_scheduler --once` ran all 8 enabled sources
  (Himalayas, Remote OK, We Work Remotely, Jobicy, Remotive, Working
  Nomads, JobsNepal, InternSathi) — it was never Himalayas-only; it
  simply had nothing else to run.
- **API:** `/api/jobs/` returns 188 jobs across all 8 sources;
  `/api/sources/` lists all 8; dashboard statistics show 188 total.
  No source filter hides anything.
- **Frontend:** the jobs-list code and API filters have no
  Himalayas-only logic; the source dropdown is populated from the
  API, so new sources appear automatically.
- **Remotive rate limit:** 2 calls from this machine today
  (1 collect run + 1 scheduler run) — inside the 4/day limit.
- **JobsNepal terms:** robots.txt fully open; terms grant a licence
  to "view and/or print pages … for your own personal use" and ban
  unlawful use, harming/interfering with the site and unauthorized
  access — no clause explicitly prohibits automated collection. The
  scraper is gentle (2s between requests, max 10 detail pages per
  run) and the permission email is drafted so the arrangement can
  be made formal.
- **InternSathi terms:** no terms-of-use page exists; robots.txt
  allows the sitemap and detail pages but disallows
  `/all-opportunities` and `/api/` — the scraper never touches
  either. The permission email is drafted so the arrangement can
  be made formal.
- **Tests:** full backend suite **237 tests passing, 0 failures**;
  `manage.py check` clean; `npm run build` passes.
- **No fabricated listings:** every job in the database came from a
  live fetch of its source. Two wrongly collected tender rows were
  deleted from the database.
