# Source Permission Inventory — Nepal IT Job Finder

**Verified live: 2026-12-06** (robots.txt, terms pages, API/RSS docs fetched with
`browser.search` / `browser.open`). No training-data claims. No API endpoint, feed
URL, or permission is listed here unless it was actually seen on a fetched page.
Where a fact could not be verified first-hand, it is marked as such.

**Rule:** a source is collected only if its verdict is **Authorized** or
**Public access permitted**. Everything else stays disabled in the Source table
until its status changes. Visibility of listings is never, by itself, permission.

## Verdicts at a glance

| # | Source | Official API | RSS/Atom | Verdict | Recommended method |
|---|---|---|---|---|---|
| 1 | Merojob | No | No | **Authorized** | Sitemap + detail pages |
| 2 | JobsNepal | No | No | **Public access permitted** | Public pages, gentle (permission email still to be sent) |
| 3 | Kumari Job | No | No | **Authorized** | Sitemap + detail pages |
| 4 | InternSathi | No | No | **Public access permitted** | Sitemap + detail pages, gentle (permission email still to be sent) |
| 5 | F3 Jobs | No | No | **Public access permitted** | Public pages, gentle crawl |
| 6 | LinkedIn Jobs | Restricted, inbound-only | No | **Prohibited** | Do not collect |
| 7 | Indeed | Partner-only, inbound-only | No | **Prohibited** | Do not collect |
| 8 | Glassdoor | No (developer page 404) | No | **Prohibited** | Do not collect |
| 9 | Wellfound | No | No | **Prohibited** | Do not collect |
| 10 | Remote OK | Yes, public JSON, no key | Not verified | **Authorized** | Official API |
| 11 | We Work Remotely | No (RSS instead) | Yes | **Authorized** | Official RSS |
| 12 | Himalayas | Yes, public JSON, no key | Yes | **Authorized** | Official API |
| 13 | Jobicy | Yes, public, no key | Yes (docs) | **Authorized** | Official API |
| 14 | Working Nomads | Undocumented JSON endpoint | Reported | **Public access permitted** | Re-verify endpoint first |
| 15 | Remotive | Yes, public JSON, no key | No | **Authorized** | Official API (max 4×/day) |
| 16 | Internshala | No | No | **Prohibited** | Do not collect |
| 17 | JobAxle | No | No | **Authorized** | Sitemap + detail pages |
| 18 | Mero Rojgari | No | No | **Authorized** | Sitemap + detail pages |
| 19 | SathiJob | No | No | **Public access permitted** | Sitemap + detail pages |

**Collecting now: 13 sources** — 9 Authorized (Remote OK, We Work Remotely,
Himalayas, Jobicy, Remotive, Merojob, Kumari Job, JobAxle, Mero Rojgari) + 4 Public access
permitted (JobsNepal, InternSathi, Working Nomads, SathiJob). F3 Jobs is
also Public access permitted in verdict but has no working scraper (its
job pages 404 to automated fetches), so it collects nothing.
**Phase 3 first integration: Himalayas** (best docs, search filters
including country, expiry date in the API). Remote OK is the simplest fallback.

---

## 1. Merojob — https://merojob.com/

**Verdict: Authorized** — written permission by email from the Merojob
team, 2026-12-06: "we the team of Merojob gives you full permission to
scrap from our website" (sender address to be confirmed). The email
overrides the old "Prohibited" verdict — the terms still ban scraping
("this license does not allow… Data scraping, automated bots, or other
tools for collecting or mining personal or professional data" and
"copying data for third-party platforms",
https://merojob.com/terms-and-conditions, fetched in full), but the
team's written permission is the arrangement now. Scraper built and
live-tested 2026-12-06 (`backend/scrapers/sources/merojob.py`).

- **Official API?** No. No public API or docs. `api.merojob.com` exists but only
  serves images/media (internal, undocumented).
- **RSS/Atom feed?** No. None found in robots.txt, sitemap, or search.
- **Automated access permitted?** Yes — email permission 2026-12-06 (see
  above). robots.txt is permissive (`User-agent: *`, empty `Disallow:`,
  `Content-Signal: ai-train=no`) and the sitemap index lists a job-post
  sitemap (`sitemap-job_post-1.xml.gz`, 390 URLs).
- **Permission required?** Granted in writing — see above.
- **Login needed?** No to view listings. Login is required to apply.
- **JS rendering?** The search page is JS-rendered (no job data in the
  static HTML), but detail pages are server-rendered with a schema.org
  JobPosting JSON-LD block — so the sitemap, not the search page, is the
  index.
- **IT search page?** Yes — https://merojob.com/search?q=Software
  (`?q=` plus `job_level`, `education_level` filters) — but it cannot be
  scraped from static HTML.
- **Nepal listings?** Yes — Kathmandu, Lalitpur, Bhaktapur, etc.
- **Collectable fields:** title, company, industry,
  level, job type, vacancy count, location, experience, salary, skills,
  published date, views, deadline ("Apply Before"), description, education,
  company profile. Apply link/email hidden behind login.
- **Recommended method:** Sitemap index -> job-post sitemap -> detail
  pages for URLs not already in the database; 2s between requests, at most
  20 detail pages per run, newest sitemap entries first (the sitemap lists
  oldest first), expired listings skipped. The server is slow — 60s read
  timeout (first live run timed out twice at 30s).
- **Allowed frequency:** 60 minutes (scheduler default; no limit stated by
  the team).

## 2. JobsNepal — https://www.jobsnepal.com/

**Verdict: Public access permitted** — robots.txt is fully open and the
terms contain no clause that explicitly prohibits automated collection,
so this scraper is built on the user's direct order, gently (see the
scraper docstring). The permission-request email in
docs/permission-request-jobsnepal.md should still be sent to make the
arrangement formal.

- **Official API?** No. **RSS/Atom feed?** No.
- **Automated access permitted?** Yes, gently. robots.txt is fully open
  (`User-agent: *`, empty `Disallow:`). The terms have no scraping
  clause, but the licence says *"You may view and/or print pages from
  JobsNepal.com for your own personal use"* — an aggregator exceeds
  personal use, which is why the permission email should still be sent.
- **Permission required?** No written permission shown; the verdict
  rests on robots.txt + the absence of any ban (see above). Terms
  (https://www.jobsnepal.com/contents/12/terms-and-conditions, fetched in full)
  end with *"contact us at info@jobsnepal.com"*.
- **Login needed?** No. **JS rendering?** No — listings appear in HTML.
- **IT search page?** Yes — the homepage is the search page
  (https://jobsnepal.com/); e.g. https://www.jobsnepal.com/it-consultant-144807.
- **Nepal listings?** Yes — Nepal jobs, NGO/INGO and private sector.
- **Collectable fields:** title, company, posted date,
  apply-before deadline, location, description (often free-text notices),
  application email/link (usually inside the description). Level, vacancies and
  salary appear only when the poster includes them.
- **Recommended method:** Homepage HTML + detail pages, gentle (2s
  between requests, first page only, a few detail pages per run).
  Only entries whose detail page carries a "Job posted on / Apply
  before" line are collected — that separates real job postings from
  the tender notices and EOIs that dominate the homepage.
  Scraper built and live-tested 2026-12-06
  (`backend/scrapers/sources/jobsnepal.py`).
- **Allowed frequency:** 60 minutes (scheduler default; no limit stated
  by the site).

## 3. Kumari Job — https://www.kumarijob.com/

**Verdict: Authorized** — written permission by email from the Kumari
Job team, 2026-12-06: "We the kumarijob team give you full permission
for your project" (sender address to be confirmed). The email overrides
the old "Prohibited" verdict — the terms still ban scraping, harvesting,
and extraction (*"Users must not… Scrape, harvest, copy, or extract data
through unauthorized automated tools"* and must not reproduce/distribute
content *"without prior written permission"*
https://www.kumarijob.com/terms-condition, fetched), but the team's
written permission is the arrangement now. Scraper built and live-tested
2026-12-06 (`backend/scrapers/sources/kumarijob.py`).

- **Official API?** No. robots.txt disallows `/api/` (internal only).
  **RSS/Atom feed?** No.
- **Automated access permitted?** Yes — email permission 2026-12-06 (see
  above). robots.txt allows `/sitemap.xml` and `/search` and lists a
  sitemap index with a job sitemap (`sitemap-jobs.xml`, 244 URLs).
- **Permission required?** Granted in writing — see above.
- **Login needed?** No to view. Account needed to apply.
  **JS rendering?** No — detail pages are server-rendered with a
  schema.org JobPosting JSON-LD block. The block is malformed on this
  site (unescaped quotes inside the description HTML, unterminated
  identifier value), so the scraper reads the fields with regexes
  instead of json.loads.
- **IT search page?** Yes —
  https://www.kumarijob.com/jobs-in-nepal/it-programming-development and
  https://www.kumarijob.com/job-listing/it-jobs-in-nepal.
- **Nepal listings?** Yes — Kathmandu, Pokhara, Lalitpur, etc.
- **Collectable fields:** title, company, location, salary, level,
  experience, job type, industry/category, posted date, expiry date,
  description, skills. Salary comes from the Job Overview table
  ("Nrs. 30K-40K Monthly").
- **Recommended method:** Sitemap index -> job sitemap -> detail pages
  for URLs not already in the database; 2s between requests, at most 20
  detail pages per run, newest sitemap entries first, expired listings
  skipped. The slug is the job title, so non-IT slugs are skipped
  without a request — otherwise the 20-page budget is eaten by the
  newest non-IT listings and buried IT jobs are never reached. Every
  request uses a fresh HTTP session: the site drops reused keep-alive
  connections (2nd request on one session hangs to the 60s timeout;
  verified live 2026-12-06). Also added to the shared normalizer:
  "software support", "technical support", "it engineer", "network
  engineer", "ai enablement", "graphics designer" count as IT (bare
  "engineer" still does not — civil/electrical/mechanical are not IT).
- **Allowed frequency:** 60 minutes (scheduler default; no limit stated by
  the team).

## 4. InternSathi — https://internsathi.com/

**Verdict: Public access permitted** — robots.txt ALLOWS the sitemap
and detail pages (`Allow: /`) and no terms page exists to grant or forbid
anything further, so this scraper is built on the user's direct order,
gently (see the scraper docstring). It NEVER touches the disallowed
paths. The permission-request email in
docs/permission-request-internsathi.md should still be sent to make the
arrangement formal.

- **Official API?** No. robots.txt disallows `/api/` (internal only).
  **RSS/Atom feed?** No.
- **Automated access permitted?** Yes for the sitemap and detail pages
  only — never the main listing. robots.txt:
  `Allow: /` generally, but `Disallow: /all-opportunities`, `Disallow: /api/`,
  `Disallow: /dashboard/`, `Disallow: /private-internship`.
- **Permission required?** No written permission shown; the verdict
  rests on robots.txt (sitemap + detail pages allowed) + the absence
  of any ban. No terms-of-service page could be found
  (checked sitemap https://internsathi.com/sitemap.xml and search; only a
  privacy policy exists). Contact: info@internsathi.com.
- **Login needed?** No to view; account presumably needed to apply
  (not directly verified).
- **JS rendering?** Unclear — fetched homepage showed no listings (marketing
  copy only); category-page fetch was rate-limited (HTTP 429).
- **IT search page?** Partially verified. Category pages exist, e.g.
  https://internsathi.com/internships/digital-marketing (from sitemap; page
  itself not fetched). A dedicated IT category URL was not verified.
- **Nepal listings?** Yes — internships across Nepal (Kathmandu, Lalitpur,
  Baneshwor, remote).
- **Collectable fields:** title, company, location
  (onsite/remote), stipend/salary, level, openings, experience, duration,
  application-ends deadline, description, required skills.
- **Recommended method:** Sitemap -> detail pages for URLs not already in
  the database (2s between requests, at most 20 per run), and never
  scrape `/all-opportunities` or `/api/`. Scraper built and live-tested
  2026-12-06 (`backend/scrapers/sources/internsathi.py`).
- **Allowed frequency:** 60 minutes (scheduler default; no limit stated
  by the site).

## 5. F3 Jobs — https://www.f3jobs.com/

**Verdict: Public access permitted** — robots.txt explicitly allows all
crawling and no terms page forbids automated access. **Caveat:** no terms page
could be located at all (checked sitemap + search), so this verdict rests on
robots.txt alone — confirming with the site owners is still advisable.

- **Official API?** No (unverified edge). No API docs found. robots.txt lists
  a second sitemap at `https://api.f3jobs.com/api/sitemap.xml` (an API
  subdomain exists), but its sitemap could not be fetched (HTTP 429) and no
  developer documentation was found.
- **RSS/Atom feed?** No. None found.
- **Automated access permitted?** Yes, per robots.txt: `User-agent: * /
  Allow: /`, plus explicit `Allow: /` for GPTBot, ClaudeBot, PerplexityBot,
  Google-Extended, CCBot and others. Only `/admin`, `/bookmarks`, `/signin`,
  `/register`, `/auth/` are disallowed.
- **Permission required?** No — nothing found requires asking first.
- **Login needed?** No. **JS rendering?** Unclear — company cards appear in
  fetched HTML, but the job list at `/jobs` was not fetched (HTTP 429).
- **IT search page?** Yes — the whole site is IT-only (*"IT & Tech Jobs in
  Nepal"*, *"468 live roles"*, *"Updated nightly"*). Jobs page
  https://www.f3jobs.com/jobs is in the sitemap (content not verified).
- **Nepal listings?** Yes — exclusively Nepal IT jobs. The site itself states
  it *"scrapes careers pages of Nepal's top IT companies every night"* and
  applying happens *"directly on the company's own website."*
- **Collectable fields (verified):** company name, sector, location, active
  job count per company. Individual job title, skills, and deadline fields
  were **not** verified (the `/jobs` fetch failed).
- **Recommended method:** Public pages; respect robots.txt; keep the crawl
  gentle (e.g. once daily — the site itself updates nightly).
- **Allowed frequency:** Not stated by the source.
- **Status 2026-12-07:** no scraper exists — the job pages 404 to
  automated fetches, so F3 Jobs collects nothing. It stays in the
  Nepali-source list (`jobs.models.NEPALI_SOURCE_NAMES`) for when a
  working collection method is found.

## 6. LinkedIn Jobs — https://www.linkedin.com/jobs/

**Verdict: Prohibited** — robots.txt and User Agreement expressly forbid
automated access without LinkedIn's express permission; the only jobs API posts
jobs in, it does not read listings out.

- **Official API?** Yes — restricted, inbound-only. Docs actually opened:
  https://learn.microsoft.com/de-de/linkedin/talent/job-postings/api/create-jobs
  — *"As a LinkedIn partner, use `jobPostingOperationType: CREATE`…"*,
  endpoint `POST https://api.linkedin.com/rest/simpleJobPostings:batchCreate`,
  OAuth 2.0 client credentials, max 100 postings/batch. It creates/updates/
  closes jobs. No search/read-listings endpoint was found.
- **RSS/Atom feed?** No. No official outbound jobs RSS found.
- **Automated access permitted?** No. robots.txt (fetched): *"# The use of
  robots or other automated means to access LinkedIn without the express
  permission of LinkedIn is strictly prohibited"*; also
  `Disallow: /jobs?runSearch*`, `Disallow: /jobs-guest/`,
  `Disallow: /api/jobPostings/jobs*`. User Agreement (effective 3 Nov 2025),
  §8.2: *"Develop, support or use software, devices, scripts, robots… to
  scrape or copy the Services."*
- **Permission required?** Yes — express permission; robots.txt gives contact
  `whitelist-crawl@linkedin.com` (for approved search engines only).
- **Login needed?** Partially verified — yes for full use. The fetched /jobs/
  page (no login) showed only category links, no listings; full search/apply
  is account-based.
- **JS rendering?** Yes — fetched /jobs/ text contained no listings, only
  categories and marketing copy.
- **IT search page?** Yes — /jobs/ lists an "Information Technology" category
  link. Its exact URL is **not verified** (open attempt failed HTTP 429) — do
  not use a guessed URL.
- **Nepal listings?** Yes (search-indexed, not live-opened): e.g. Trainee
  WordPress Developer at Web Experts Nepal — Kathmandu; Support Engineer at
  TechBucket Pvt. Ltd. — Kathmandu; plus remote Nepal roles.
- **Collectable fields (search-indexed only):** title, company, location,
  seniority level, employment type, industry, posted age, description snippet.
- **Recommended method:** Do not collect. Manual entry only, for individual
  research.
- **Allowed frequency:** Not stated.

## 7. Indeed — https://www.indeed.com/

**Verdict: Prohibited** — Terms §D.21 bans bots/scrapers without express
written permission, robots.txt disallows `/viewjob` and `/rss`, and the APIs
are partner-only and inbound.

- **Official API?** Yes — partner-only, inbound-only. Docs actually opened:
  https://docs.indeed.com/job-postings/ — *"Create and manage job postings on
  Indeed"*, ATS partners via Job Sync API, agencies via Job Update API,
  publishing partners via Publisher JavaScript Plugin. No open job-search/read
  API on that page.
- **RSS/Atom feed?** No — not verified as usable, and robots.txt forbids it
  (`Disallow: /rss`, `Disallow: /*?rss`). Old third-party blogs cite
  `rss.indeed.com/rss?q=…` — **not** opened, do not use it.
- **Automated access permitted?** No. Terms of Service (fetched, last updated
  29 Sep 2026), §D.21: *"Use any automated system (bots, scrapers, spiders, AI
  or Agentic AI) to access, data-mine, or submit content to the Site, in bulk
  or otherwise, without Indeed's express written permission…"* The robots.txt
  `User-agent: * / Allow: /` is therefore **not** a general scraping
  permission — detail pages are disallowed (`Disallow: /viewjob`,
  `Disallow: /m/viewjob`) and named scrapers get `Disallow: /`.
- **Permission required?** Yes — express written permission.
- **Login needed?** No for search (search pages are indexed without login).
- **JS rendering?** Yes — fetched home page returned only 4 lines of text, no
  listings/search form.
- **IT search page?** Yes — e.g.
  https://www.indeed.com/q-nepal-kathmandu-jobs.html.
- **Nepal listings?** Yes — Nepal/Kathmandu jobs and remote Kathmandu roles
  are indexed.
- **Collectable fields (search-indexed only):** title, company, location,
  description snippet, pay where shown, job type.
- **Recommended method:** Do not collect (automated). Manual entry only.
- **Allowed frequency:** Not stated.

## 8. Glassdoor — https://www.glassdoor.com/

**Verdict: Prohibited** — Terms ban scraping without express written
permission, an account is required for most services, robots.txt disallows
search/job-view/RSS/API paths, and the developer page is gone (404).

- **Official API?** No (current). The developer page listed in robots.txt,
  https://www.glassdoor.com/developer/index.htm, was opened and returned
  **HTTP 404**. No current public/partner API docs page was found or opened.
- **RSS/Atom feed?** No. robots.txt: `Disallow: /rss/*`.
- **Automated access permitted?** No. Terms of Use (fetched, revised 1 Jul
  2026), §4.3.16: *"Introduce software or automated agents to the services,
  or access the services so as to produce multiple accounts, generate automated
  messages, or to scrape, strip, or mine data from the services without our
  express written permission."* robots.txt also disallows `/search/`,
  `/jobview/`, `/api/`, `/api-web/`, `/graph`.
- **Permission required?** Yes — express written permission; no partnership/
  contact route for a jobs API was found.
- **Login needed?** Yes. Terms §2.1: *"You must create an account and provide
  certain personal data to access most of our services."*
- **JS rendering?** Yes — fetched home page contained no listings.
- **IT search page?** Yes in principle, but no working IT-filter search URL
  was opened (robots.txt disallows `/search/`).
- **Nepal listings?** Partially verified — Kathmandu salary data is indexed
  (e.g. Senior IT Assistant NPR 57K–62K/mo), but no Nepal IT job listing page
  was verified.
- **Collectable fields (search-indexed only):** title, company, location
  (Kathmandu), salary/pay range in NPR, company star rating.
- **Recommended method:** Do not collect. Manual entry only.
- **Allowed frequency:** Not stated.

## 9. Wellfound — https://wellfound.com/

**Verdict: Prohibited** — Terms ban copying via "harvesting, collection or
'scraping'" and automated systems above human load; robots.txt disallows
`/search` and `/_jobs/`; no public jobs API exists.

- **Official API?** No public jobs API. No official developer/API docs page
  was found or opened.
- **RSS/Atom feed?** No. No official jobs RSS found.
- **Automated access permitted?** No. Wellfound General Terms (last updated
  5 Jun 2020): *"copy, disclose or distribute Content except as expressly
  permitted by the Terms (including through the use of automated or
  non-automated harvesting, collection or 'scraping')"* and *"use any automated
  system (including a spider, robot, or offline reader) to access the Site or
  Services in a manner that takes more bandwidth or produces greater load on
  Wellfound's network or servers than a human can reasonably produce."* Only
  public search engines are granted revocable copying permission. robots.txt
  (fetched): `Disallow: /_jobs/`, `Disallow: /search`,
  `Disallow: /jobs/signup`, `Disallow: /auth/`.
- **Permission required?** Yes — nothing grants automated collection to anyone
  but public search engines.
- **Login needed?** Unclear — not fully verified. Guest listing view is
  indexed, but applying requires an account.
- **JS rendering?** Yes (per available evidence) — fetched home page contained
  no listings.
- **IT search page?** Yes — jobs board at wellfound.com/jobs; Nepal page
  https://Wellfound.com/location/nepal (search-indexed, *"4 results total"*).
- **Nepal listings?** Yes (search-indexed): ICIMOD *"In office • Kathmandu"*,
  a *"Remote only • Everywhere"* role, LILT *"Remote • Kathmandu"*.
- **Collectable fields (search-indexed only):** company name, size, stage,
  salary range, work mode, location, years of experience, posted age.
- **Recommended method:** Do not collect. Manual entry only.
- **Allowed frequency:** Not stated (only the "greater load than a human can
  reasonably produce" limit in the Terms).
- **Caveat:** Wellfound's own terms URL could not be opened directly; the
  terms evidence is a verbatim transcription of Wellfound's own page
  (apis.io, read 2026-11-10). Re-verify from Wellfound directly before
  relying on it for a legal decision.

## 10. Remote OK — https://remoteok.com/

**Verdict: Authorized** — official public JSON API; its own terms (embedded in
the API response) grant use in exchange for a follow link-back and naming
Remote OK.

- **Official API?** Yes. `https://remoteok.com/api` fetched live — returns a
  JSON array of current listings, no key. First element is a legal notice, not
  a job. No separate docs page found; the terms live in the response itself.
- **RSS/Atom feed?** Not verified — no RSS URL found on any page fetched.
  The JSON API is the feed.
- **Automated access permitted?** Yes. robots.txt: `User-agent: * …
  Allow: /` plus `Crawl-delay: 1`. API legal notice: *"Please link back (with
  follow, and without nofollow!) to the URL on Remote OK and mention Remote OK
  as a source… If you do not we'll have to suspend API access."*
- **Permission required?** No — the link-back condition is the permission.
- **Login needed?** No.
- **JS rendering?** Yes, effectively — homepage shows filters but no job rows;
  listings come via the API/JS. Use the API, not the HTML.
- **IT search page?** Yes — homepage category filters (Programming, Design,
  Sales…); API supports a tag filter (e.g. `?tag=python`, per third-party
  live tests).
- **Nepal-eligible?** Yes — Nepal appears in the homepage location filter;
  per-listing `location` field (often empty or "Worldwide"/region-restricted,
  so filter per listing).
- **Collectable fields (seen in live API response):** slug, id, date/epoch,
  company, company_logo, position, tags, description (HTML), location,
  salary_min, salary_max, apply_url, url. **No deadline field.**
- **Recommended method:** Official API.
- **Allowed frequency:** `Crawl-delay: 1` in robots.txt (1 sec between
  requests). No API rate limit published; fetch a few times a day at most
  (single snapshot feed).

## 11. We Work Remotely — https://weworkremotely.com/

**Verdict: Authorized** — official public RSS; its RSS page states *"Anyone
can use the feed, all we ask is that you attribute the links back to We Work
Remotely."*

- **Official API?** No JSON API. The posting API is employer-facing only.
  The public feed is RSS.
- **RSS/Atom feed?** Yes — `https://weworkremotely.com/remote-jobs.rss`
  fetched live (full job items with descriptions). Category feeds exist, e.g.
  `https://weworkremotely.com/categories/remote-programming-jobs.rss`.
- **Automated access permitted?** Yes. robots.txt: `User-agent: * / Allow: /`,
  only `/admin/`, `/account/`, `/job-seekers/…`, `/manage-company/`
  disallowed.
- **Permission required?** No.
- **Login needed?** No. **JS rendering?** No — RSS is plain XML.
- **IT search page?** Yes — per-category RSS feeds (All Programming,
  Back-End, Front-End, Full-Stack, DevOps & Sysadmin).
- **Nepal-eligible?** Yes, per listing — each item has a `region` field;
  fetched items showed "Europe Only" and "USA Only" as well as worldwide
  roles, so eligibility must be checked per listing.
- **Collectable fields (seen in live RSS):** title ("Company: Role" — company
  baked into title), region, country, state, skills, category, type,
  description (HTML), pubDate, expires_at (30 days after posting), guid, link,
  headquarters, logo.
- **Recommended method:** RSS.
- **Allowed frequency:** Not stated.

## 12. Himalayas — https://himalayas.app/

**Verdict: Authorized** — official free public JSON API with full docs;
*"You can show the jobs on your own job board, site or app without asking us
first."*

- **Official API?** Yes. Docs `https://himalayas.app/docs/remote-jobs-api`
  opened live: *"The Himalayas Remote Jobs API is a free public JSON API… No
  API key is required."* Endpoints: `GET /jobs/api` (browse,
  cursor-paginated), `GET /jobs/api/search` (keyword/country/seniority/
  timezone filters), single-job check by guid. `https://himalayas.app/jobs/api?limit=5`
  fetched live and returned jobs. OpenAPI spec at
  `https://himalayas.app/docs/openapi.json`; free API keys available for
  higher limits.
- **RSS/Atom feed?** Yes — `https://himalayas.app/jobs/rss`, 100 most recent
  jobs (per official docs `https://himalayas.app/docs/remote-jobs-rss`; the
  feed URL itself was not opened this session).
- **Automated access permitted?** Yes. robots.txt: `User-Agent: * / Allow: /`
  (only `/apply` and paginated `?page=` variants disallowed). Docs: *"job
  pages… are protected against automated traffic"* — use the API, not page
  scraping.
- **Permission required?** No — *"without asking us first"*, provided you use
  the API's `applicationLink`, show visible Himalayas credit, and do **not**
  pass jobs on to other job boards/aggregators/Google Jobs/LinkedIn.
- **Login needed?** No (key optional; key needs email/Google sign-up only for
  higher limits).
- **JS rendering?** No — API is JSON.
- **IT search page?** Yes — search API with `q`, `country`, `worldwide`,
  `seniority`, `employment_type`, `company`, `timezone`, `sort`, `page`.
- **Nepal-eligible?** Yes — `locationRestrictions` array per job (empty =
  worldwide); search API has a `country` filter. Many listings are US-only,
  so filter.
- **Collectable fields (seen in live API response + docs):** title, excerpt,
  companyName, companySlug, companyLogo, employmentType, minSalary, maxSalary,
  salaryPeriod, seniority, currency, locationRestrictions,
  timezoneRestrictions, categories, parentCategories, description, pubDate,
  **expiryDate**, applicationLink, guid.
- **Recommended method:** Official API (search endpoint for Nepal/worldwide IT
  roles). **Phase 3 first integration.**
- **Allowed frequency:** Keyed: 60/min, 10,000/day. Unkeyed: shared public
  allowance (a third-party test hit 429 after ~20 requests). Docs: *"Re-read
  the feed daily"*; browse cached up to 2h, search up to 1h; RSS regenerates
  once a day.

## 13. Jobicy — https://jobicy.com/

**Verdict: Authorized** — official public API + RSS with written fair-use
terms; *"You may use Jobicy listings in your own products… without requesting
individual permission."*

- **Official API?** Yes. Docs `https://jobi.cy/apidocs` opened live
  ("Remote Jobs API/RSS Feed – Jobicy"): *"No API key… No account or
  authentication header is required."* Endpoint `https://jobicy.com/api/jobs`
  fetched live — returned 100 jobs with `nextCursor`. Filters: `count`, `geo`,
  `industry`, `tag`, `level`, `type`, `employer`, `order`; status check at
  `/api/jobs/status?ids=…`. (Optional paid Commercial API only adds direct ATS
  apply links, $0.01/job.)
- **RSS/Atom feed?** Yes — documented on the official docs page and in
  Jobicy's official GitHub examples repo; docs page
  `https://jobicy.com/jobs-rss-feed`. The RSS feed URL itself was not opened
  this session (page-fetch rate limit).
- **Automated access permitted?** Yes. robots.txt allows `*` except
  query-param/search/account paths. Fair use: *"Clearly credit Jobicy as the
  original source"* and keep apply links pointing to the original Jobicy URL.
- **Permission required?** No — explicitly: use *"without requesting
  individual permission"*; commercial use also allowed without a separate
  agreement.
- **Login needed?** No. **JS rendering?** No — API is JSON.
- **IT search page?** Yes — `industry=engineering`, `tag=python,react`,
  `geo=apac`, `type=internship`, etc., verified in the live docs.
- **Nepal-eligible?** Yes, per listing — `jobGeo` field (e.g. "Anywhere",
  "Germany, UK, USA"); `geo` filter includes `apac`. Check `jobGeo` per
  listing; no Nepal-specific filter seen.
- **Collectable fields (seen in live API response + docs):** id, url, jobSlug,
  jobTitle, companySlug, companyName, companyLogo, jobIndustry, jobType,
  jobLevel, jobGeo, jobExcerpt, jobDescription (HTML), pubDate,
  **expiryDate**, salaryMin, salaryMax, salaryCurrency, salaryPeriod.
- **Recommended method:** Official API.
- **Allowed frequency:** Stated limit **30 requests/second per IP** (shared
  across endpoints; honour `Retry-After` on 429). Jobicy's own GitHub examples
  advise starting a new automated sync **no more than once per hour** (cursor
  requests within one sync excepted). Cache responses.

## 14. Working Nomads — https://www.workingnomads.com/

**Verdict: Public access permitted** — robots.txt allows all crawling; a JSON
feed is reported working by third-party live inspection. **Caveat:** the
endpoint itself was **not** re-verified first-hand this session (see below),
and it is undocumented — re-check before building on it.

- **Official API?** No documented/official API found. An **undocumented
  exposed JSON endpoint** `https://www.workingnomads.com/api/exposed_jobs/` is
  used by the site's own widget/RSS readers and was read live by third parties
  (voiddo.com, 26 Oct 2026: *"39 jobs… each with title, company, category,
  tags, location and pub_date"*; also used in public GitHub projects). Direct
  fetch attempted this session failed only because the page fetcher hit its own
  rate limit (HTTP 429) — not a source failure — so treat as
  third-party-verified, not first-party.
- **RSS/Atom feed?** Yes, reported — `https://www.workingnomads.com/jobsrss/development`
  (category RSS, per GitHub code) and
  `https://www.workingnomads.com/jobsrss?category=development` as fallback.
  Note: `https://www.workingnomads.com/jobs.rss` returned **404** when fetched
  this session — do not use that URL. The `/jobsrss/…` URLs were not opened
  directly this session.
- **Automated access permitted?** Yes, per robots.txt: `User-agent: *
  / Disallow:` (empty = everything allowed). No terms page stating a scraping
  ban was found.
- **Permission required?** Unclear — no official API docs, terms, or
  partnership/contact route for data use was found; nothing forbids it either.
- **Login needed?** No (listings are public; homepage fetched without login).
- **JS rendering?** Yes — fetched homepage returned only 7 lines (headline +
  tagline, no job listings), so listings load via JS/API.
- **IT search page?** Yes, reported — category-based feeds/pages (e.g.
  development); not directly opened this session.
- **Nepal-eligible?** Yes — homepage: *"100% fully remote jobs worldwide…
  work remotely from home or anywhere in the world."* Per-listing check still
  advised.
- **Collectable fields (per third-party live reads, not first-hand):** title,
  company_name, category_name, tags (single comma-separated string), location,
  pub_date, url, description. **No deadline field reported.**
- **Recommended method:** Public page / undocumented JSON endpoint — use
  cautiously; **re-verify the endpoint live before relying on it**, and fall
  back to the `/jobsrss` feed or manual entry if it disappears.
- **Allowed frequency:** Not stated.

## 15. Remotive — https://remotive.com/

**Verdict: Authorized** — official public API whose own legal notice grants
access for sharing jobs further, with link-back + credit conditions.

- **Official API?** Yes. `https://remotive.com/api/remote-jobs` fetched live —
  returns JSON (`job-count`, `jobs` array), no key. Filters per Remotive's
  official GitHub README (`github.com/remotive-com/remote-jobs-api`):
  `?category=software-dev`, `?company_name=`, `?search=`, `?limit=`. Docs URL
  named in the API response is `https://remotive.com/api-documentation`, but
  that page returned **HTTP 403** to the fetcher this session — do not treat
  the 403 as proof the docs don't exist; the API response and official GitHub
  README carry the same terms.
- **RSS/Atom feed?** No RSS feed found/verified.
- **Automated access permitted?** Yes for the API, with conditions — API legal
  notice (fetched live in the response): *"API documentation and access is
  granted so that developers can share our jobs further… Please link back to
  the URL found on Remotive AND mention Remotive as a source… If you don't do
  that, we'll terminate your API access."* Also: *"Do not submit Remotive jobs
  to third Party websites, including… Jooble, Neuvoo, Google Jobs, LinkedIn
  Jobs"* and *"Displaying our jobs in order to collect signups/email
  addresses… constitutes a breach."* **Tension:** robots.txt (fetched 2026-09-28
  copy) says `Disallow: /api/*` and `Disallow: /jobs/*` for generic crawlers —
  so use the API directly as a data client, not a web crawler, and respect its
  conditions. Jobs are delayed 24h in the public API; a private paid API
  exists (hello@remotive.com, "starting budget $5k/mo").
- **Permission required?** No for the public API; yes (email them) only for
  the private/real-time API.
- **Login needed?** No. **JS rendering?** No — API is JSON.
- **IT search page?** Yes — `?category=software-dev` (per official GitHub
  README); site category path `/remote-jobs/software-development/…` seen in
  fetched API data.
- **Nepal-eligible?** Yes, per listing — `candidate_required_location` field
  (e.g. "Americas, LATAM, Canada, USA timezones"); some roles are worldwide.
  Check per listing.
- **Collectable fields (seen in live API response):** id, url, title,
  company_name, company_logo, category, tags, job_type, publication_date,
  candidate_required_location, salary (free text, e.g. "$57K - $67K"),
  description (HTML). **No deadline field.**
- **Recommended method:** Official API.
- **Allowed frequency:** Stated in the API notice: **max 4 times a day**;
  *"excessive requests (more than 2x per minute) will be blocked."*

## 16. Internshala — https://internshala.com/

**Verdict: Prohibited** — Terms ban data mining/extraction, and robots.txt
disallows all listing search/detail paths. India-focused; no Nepal eligibility.

- **Official API?** No. No public API, data feed, or developer page found.
- **RSS/Atom feed?** No RSS/Atom feed found.
- **Automated access permitted?** No. robots.txt (fetched live):
  `Disallow: /api/`, `Disallow: /internship/details/`,
  `Disallow: /job/details/`, `Disallow: /internship/search/`,
  `Disallow: /job/search/` (plus `Disallow: /*?*`). Terms (as quoted from
  Internshala's terms page by a third-party review this session): users are
  *"specifically prohibited from"* *"using any data mining or similar data
  gathering or extraction methods"* and *"downloading, copying, or
  retransmitting any or all of the Site or the Content" without a written
  licence*; a separate section bans *"bots, spiders, scripts"* to *"extract,
  scrape, crawl, data mine"* content without written consent.
- **Permission required?** Yes — a written licence/consent would be needed;
  no public permission route was found.
- **Login needed?** No — listing pages are public and readable without
  logging in (per third-party report).
- **JS rendering?** Unclear / not verified — listing pages were not fetched
  this session.
- **IT search page?** Yes, pages exist (`/internship/search/`,
  `/job/search/` per robots.txt) — but they are **disallowed for crawlers**,
  so do not collect from them.
- **Nepal-eligible?** No — India-focused platform (internships/fresher jobs
  for Indian students); no Nepal eligibility found.
- **Collectable fields:** Not verified — listing pages were not fetched this
  session, so no field list is claimed.
- **Recommended method:** Manual entry only (a human browsing and noting
  listings by hand) — or do not collect.
- **Allowed frequency:** Not applicable (automated collection prohibited).
- **Caveat:** the terms page itself (`https://internshala.com/terms/`) was
  **not** opened first-hand this session (page-fetcher rate limit); the ban is
  quoted via a third-party article and corroborated by the live robots.txt.
  The verdict (Prohibited) is safe on robots.txt alone.

## 17. JobAxle — https://jobaxle.com/

**Verdict: Authorized** — written permission from the JobAxle team,
2026-12-07, shown by the user as a screenshot of the message:
"Hello Ayush. We the team member of JobAxle give you full permission
to scrap from our website. Have a great coding time." (sender address
to be confirmed — the screenshot is cropped and shows only "to me").
Scraper built and live-tested 2026-12-07
(`backend/scrapers/sources/jobaxle.py`).

- **Official API?** No. No public API or docs.
- **RSS/Atom feed?** No. None found in robots.txt, sitemap, or search.
- **Automated access permitted?** Yes — written permission 2026-12-07
  (see above). robots.txt is permissive (`User-agent: *`,
  `Allow: /jobs/`, `Allow: /search/`, `Allow: /`, `Disallow:
  /axletech/`, `Disallow: /admin/`, `Disallow: /auth/`) and lists the
  sitemap (`Sitemap: https://jobaxle.com/sitemap.xml`). The terms page
  (https://jobaxle.com/home/pages/terms-and-condition, fetched in full
  2026-12-07) contains no scraping, crawling, or automation ban in the
  text that could be read — it is mostly a privacy policy.
- **Permission required?** Granted in writing — see above.
- **Login needed?** No to view listings. Login is required to apply.
- **JS rendering?** Detail pages are Next.js but server-rendered with
  a schema.org JobPosting JSON-LD block — the job data is in the
  static HTML. The sitemap is a FLAT list (not an index): 8,021 URLs
  on 2026-12-07, 7,748 of them `/jobs/<slug>`, the rest /about,
  /contact and /job_category/ pages.
- **IT search page?** The homepage is IT-focused ("IT Jobs in Nepal |
  IT Engineering Vacancy in Nepal"), but the sitemap, not the search
  page, is the index.
- **Nepal listings?** Yes — Kathmandu, Lalitpur, Bhaktapur, etc.
- **Collectable fields:** title, company, location, posted date
  (`datePosted`), deadline (`validThrough`), employment type, short
  description. baseSalary is the string "negotiable" in every block
  checked, so no salary is ever recorded. Apply link is the listing
  URL itself.
- **Recommended method:** Flat sitemap -> detail pages for URLs not
  already in the database; 2s between requests, at most 20 detail
  pages per run, newest lastmod first (the sitemap lists one slug
  twice when its lastmod changes — the scraper never fetches the same
  slug twice in one run). Expired listings skipped.
- **Allowed frequency:** 60 minutes (scheduler default; no limit stated
  by the team).

## 18. Mero Rojgari — https://merorojgari.com/

**Verdict: Authorized** — written permission from the Mero Rojgari team,
2026-12-07, shown by the user as a screenshot of the message (subject
"Permission", sender display name "Mero Rojgari", 12:44): "We the
merrojgari team give you full permission to scrap from our website
with permission . Thank you for taking our response ayush" (sender
email address to be confirmed — the screenshot shows only the display
name "Mero Rojgari", no email address). Scraper built and live-tested
2026-12-07 (`backend/scrapers/sources/merorojgari.py`).

- **Official API?** No. No public API or docs.
- **RSS/Atom feed?** No. None found in robots.txt, sitemap, or search.
- **Automated access permitted?** Yes — written permission 2026-12-07
  (see above). robots.txt is permissive for the job pages
  (`User-agent: *`, `Allow: /`, `Disallow: /wp-admin/` and
  `/wp-content/uploads/wpforms/`, `Content-Signal: search=yes,
  ai-train=no, use=reference`) and lists the sitemap index
  (`Sitemap: https://merorojgari.com/sitemap_index.xml`). No terms
  page with a scraping ban was found; no scraping ban was seen in
  the robots.txt text fetched 2026-12-07.
- **Permission required?** Granted in writing — see above.
- **Login needed?** No to view listings. Login is required to apply.
- **JS rendering?** No — a WordPress (WP Job Manager) site,
  server-rendered, with a schema.org JobPosting JSON-LD block on
  detail pages. The JobPosting block may sit directly in a script or
  inside an `@graph` array (the breadcrumb block on the same page
  uses @graph).
- **IT search page?** No — the site is general (government, NGO/INGO,
  banks, private sector), so the IT filter does the work. The
  sitemap index lists `job_listing-sitemap1.xml` (lastmod
  2026-12-07T07:03:50+00:00) and `job_listing-sitemap2.xml`
  (2026-12-07T06:52:44+00:00): 245 job URLs in total on 2026-12-07.
  Only the two job_listing sitemaps are used; the post, page,
  category, employer-profile, location and tag sitemaps are ignored.
- **Nepal listings?** Yes — Kathmandu, Nawalparasi, Pokhara, etc.
- **Collectable fields:** title, company, location
  (`addressLocality`, often missing — then "Nepal"), posted date
  (`datePosted`), deadline (`validThrough`), employment type (a list,
  e.g. `["FULL_TIME"]`), description. No salary figure is stated
  anywhere ("Salary: As per company policy"), so no salary is ever
  recorded. Apply link is the listing URL itself.
- **Recommended method:** Sitemap index -> the two job_listing
  sitemaps -> detail pages for URLs not already in the database; 2s
  between requests, at most 20 detail pages per run, newest lastmod
  first. Detail pages are fetched only when the slug looks IT (the
  phrase-based IT check on the slug text, or a standalone IT token
  in the slug — "it", "software", "computer", "system",
  "application", "data", ...): without this pre-filter the 20-page
  budget would be eaten every run by the newest non-IT postings and
  the IT jobs buried below them would never be reached. Recall
  trade-off, as with KumariJob: an IT job whose slug carries no IT
  word is never fetched. Expired listings skipped.
- **Allowed frequency:** 60 minutes (scheduler default; no limit stated
  by the team).

---

## 19. SathiJob — https://sathijob.com/

**Verdict: Public access permitted** — robots.txt (fetched
2026-12-07) says `User-agent: *` / `Allow: /` and lists the sitemap
(`Sitemap: https://sathijob.com/sitemap.xml`); it disallows only
/docs, /dashboard/, /api/, /onboarding/, /checkout/, /verify/,
/login/recovery/, /403, /all-opportunities, /private-internship and
assessment start/result pages — none of them job listings. No
terms-of-service page exists in the sitemap and no scraping ban was
found anywhere. The user says he got permission from the SathiJob
team, but no screenshot was shown — recorded exactly that way, so
this is NOT recorded as Authorized. Scraper built and live-tested
2026-12-07 (`backend/scrapers/sources/sathijob.py`).
InternSathi (internsathi.com) is a sister site of the same company
but a SEPARATE source with its own verdict (Permission required) —
nothing is collected from it here.

- **Official API?** No. No public API or docs.
- **RSS/Atom feed?** No. None found in robots.txt, sitemap, or search.
- **Automated access permitted?** Yes — robots.txt allows crawling
  of the job pages (see above) and no terms page bans it. No
  scraping ban was seen in the robots.txt text fetched 2026-12-07.
- **Permission required?** No written permission shown; the verdict
  rests on robots.txt + the absence of any ban (see above).
- **Login needed?** No to view listings. Login is required to apply.
- **JS rendering?** No — a Next.js site, server-rendered, with a
  schema.org JobPosting JSON-LD block on detail pages. The block
  sits directly in its own script tag (the Organization, WebSite
  and BreadcrumbList blocks are separate scripts on the same page).
- **IT search page?** The sitemap lists category pages (/jobs/it,
  /jobs/information-technology, /jobs/backend-development,
  /jobs/full-stack-development, /jobs/qa, /jobs/system-admin,
  /jobs/seo, ...) but the /jobs/it category page lists no jobs in
  its raw HTML (jobs load client-side), so it is not a usable
  listing source. The site is general (sales, marketing, HR,
  teaching, hospitality, ...), so the IT filter does the work.
  The flat sitemap holds 608 URLs on 2026-12-07: 145 detail pages
  and 69 category pages under /jobs/. Only detail pages are used;
  category, company and static pages are ignored.
- **Nepal listings?** Yes — Kathmandu, Lalitpur, etc.
- **Collectable fields:** title (with a "(ID 1323)" suffix, stripped
  on read), company (`hiringOrganization.name` — usually
  Talentsathi, the recruiting company, posting for a client),
  location (`addressLocality`, often Kathmandu — then "Nepal"),
  posted date (`datePosted`, ISO with time), deadline
  (`validThrough`, ISO with time), employment type (`FULL_TIME`),
  description (HTML with `&nbsp;` and `&#39;` entities). No salary
  figure is stated in the block, so no salary is ever recorded.
  `jobLocationType` is TELECOMMUTE on remote postings, but the
  normalizer derives work arrangement from location + description
  text only, so a remote posting's arrangement stays Not Specified
  unless its description says "remote". Apply link is the listing
  URL itself.
- **Recommended method:** Flat sitemap -> detail pages for URLs
  not already in the database; 2s between requests, at most 20
  detail pages per run, in sitemap order. Every sitemap entry
  carries the SAME lastmod (the sitemap generation time), so
  lastmod cannot order anything — the sitemap itself lists newest
  first (detail slugs carry descending numeric ids). Detail pages
  are identified structurally: their slugs always carry a level
  token (entrylevel/juniorlevel/midlevel/seniorlevel) and a type or
  arrangement token (fulltime/parttime/onsite/remote/hybrid);
  category slugs carry neither, so category pages are excluded
  without being fetched. Detail pages are fetched only when the
  slug looks IT (the phrase-based IT check on the slug text, or a
  standalone IT token in the slug — "it", "software", "computer",
  "system", "application", "data", ...): without this pre-filter
  the 20-page budget would be eaten every run by the newest
  non-IT postings (of 145 detail pages, only 18 look IT on
  2026-12-07) and the IT jobs would never be reached. Recall
  trade-off, as with KumariJob: an IT job whose slug carries no IT
  word is never fetched. Expired listings skipped.
- **Allowed frequency:** 60 minutes (scheduler default; no limit stated
  by the site).

---

## What could not be verified first-hand (gaps)

- Four page fetches failed with HTTP 429 (the fetcher's own rate limit, not
  the sources'): Merojob "All Jobs" page URL, F3 Jobs `/jobs` (individual job
  fields), InternSathi `/internships/digital-marketing` (JS rendering +
  category fields), and the `api.f3jobs.com` sitemap (whether a usable public
  API exists).
- Working Nomads `/api/exposed_jobs/` and `/jobsrss/…` endpoints were not
  re-verified first-hand (same 429); evidence is third-party live reads.
- Internshala terms page not opened first-hand (same 429); ban quoted via a
  third-party article, corroborated by live robots.txt.
- Wellfound's own terms URL could not be opened directly; evidence is a
  verbatim transcription of Wellfound's own page (apis.io, read 2026-11-10).
- Remotive `/api-documentation` returned HTTP 403 to the fetcher; terms were
  verified from the live API response and Remotive's official GitHub README.
- Himalayas RSS (`/jobs/rss`) and Jobicy RSS feed URLs were confirmed on
  official docs pages but the feed URLs themselves were not opened; the JSON
  APIs (fetched live) are the recommended methods anyway.
- LinkedIn IT-category link: fetch failed with HTTP 429; its URL is
  unverified — do not use a guessed URL.
- No source states an allowed crawl frequency except Remote OK (`Crawl-delay:
  1`), Himalayas (keyed 60/min, 10,000/day; unkeyed shared allowance),
  Jobicy (30 req/sec per IP; sync no more than once per hour), and Remotive
  (max 4×/day). All others: "not stated."

## Phase 3 shortlist (collectable sources)

| Priority | Source | Method | Why |
|---|---|---|---|
| 1 | Himalayas | Official API | Best docs, country/seniority search filters, `expiryDate` in API |
| 2 | Remote OK | Official API | Simplest — single endpoint, no key |
| 3 | Jobicy | Official API | Rich fields incl. `expiryDate`, `geo=apac` filter |
| 4 | We Work Remotely | Official RSS | Simplest RSS; `expires_at` in feed |
| 5 | Remotive | Official API | Good fields, but strictest frequency (4×/day) |
| 6 | F3 Jobs | Public pages | No working scraper — job pages 404 to automated fetches; collects nothing |
| 7 | Working Nomads | Undocumented JSON/RSS | Re-verify endpoint live before building on it |

**Do not collect (disabled in the Source table):** LinkedIn Jobs,
Indeed, Glassdoor, Wellfound, Internshala.
**No scraper, collects nothing:** F3 Jobs (Public access permitted in
verdict, but its job pages 404 to automated fetches — see §5).
JobsNepal and InternSathi collect on a Public-access-permitted verdict;
their permission-request emails should still be sent to make the
arrangement formal (info@jobsnepal.com, info@internsathi.com).

## How to re-verify

Re-check each source before Phase 3 and every few months after: fetch
`/robots.txt`, re-open the terms page, and re-open the API/RSS endpoint.
If a verdict changes, update this file and the Source row (`permission_status`)
in the same commit. A source that starts blocking requests gets disabled and
logged — never retried aggressively.
