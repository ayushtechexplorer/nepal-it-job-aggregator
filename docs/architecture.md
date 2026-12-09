# Architecture — Nepal IT Job Finder

**Phase 1 plan. Stack:** React + Vite + Tailwind frontend; Django 5.2 (LTS) +
Django REST Framework backend; SQLite now, PostgreSQL later; APScheduler as a
separate local process. No Docker, Redis, or Celery. Runs on Windows 10/11,
three terminals (backend, frontend, scheduler).

**Source rules come first:** only sources with verdict **Authorized** or
**Public access permitted** in `docs/source-inventory.md` may be collected.
Prohibited sources stay disabled; Permission-required sources stay disabled
until written permission arrives. See the inventory for the per-source verdicts
and the Phase 3 shortlist (first integration: Himalayas API).

## 1. Project layout

```
nepal-it-job-finder/
├── README.md
├── requirements.txt
├── .env.example
├── .gitignore
├── backend/
│   ├── manage.py
│   ├── config/              # settings.py, urls.py, wsgi.py, asgi.py
│   │   └── settings.py      # SQLite by default; DATABASE_URL switches to PostgreSQL
│   ├── jobs/                # App: models, admin, tests
│   │   ├── models.py        # Job, Source, SavedJob, Application, ScraperLog
│   │   ├── admin.py
│   │   └── tests/
│   ├── api/                 # App: DRF viewsets, serializers, filters, pagination
│   │   ├── serializers.py
│   │   ├── views.py
│   │   └── urls.py
│   ├── scrapers/            # Phase 3: collection engine
│   │   ├── __init__.py
│   │   ├── base_scraper.py      # common interface + shared behaviour
│   │   ├── source_registry.py   # maps Source rows to scraper classes
│   │   ├── normalizer.py        # title/category/experience/location rules
│   │   ├── deduplicator.py      # exact-URL, source-ID, fuzzy matching
│   │   └── sources/             # one module per source, e.g. himalayas.py
│   │       └── __init__.py
│   ├── scheduler/           # Phase 6: APScheduler + run_scheduler command
│   │   └── management/commands/run_scheduler.py
│   └── db.sqlite3           # local database — never committed
├── frontend/
│   ├── package.json         # react, vite, tailwindcss, axios, lucide-react
│   ├── vite.config.js       # dev proxy to Django API on :8000
│   ├── index.html
│   └── src/
│       ├── main.jsx
│       ├── App.jsx
│       ├── api/             # Axios client
│       ├── pages/           # Dashboard, Search, JobDetails, SavedJobs,
│       │                    #   Applications, Sources, ScraperLogs
│       ├── components/      # JobCard, SearchBar, FilterPanel, StatCard, …
│       └── styles/          # Tailwind; white/light-grey, dark text, green accent
└── docs/
    ├── source-inventory.md
    └── architecture.md      # this file
```

## 2. Data models

All models live in `backend/jobs/models.py`. Field lists are fixed by the
master prompt; do not invent salary, deadlines, experience, or company
details — nullable where the source does not provide them.

### Job

| Field | Type / notes |
|---|---|
| id | Auto PK |
| title | Raw title as collected |
| company_name | As collected |
| normalized_title | Lowercased, trimmed, common variants unified (e.g. "Python Developer" / "Python Dev") |
| job_category | Choice: the 8 user-approved categories (Software Development, Web Development, Mobile App Development, AI & Data, QA & Testing, DevOps & Cloud, Cybersecurity & Networking, UI/UX & Graphic Design) + Other IT Roles fallback (see §3) |
| job_type | Choice: full-time, part-time, internship, contract, not specified |
| experience_level | Choice: Internship, Fresher, Entry-level, Junior, Mid-level, Senior, Experienced, Not specified (see §3) |
| location | Free text as collected, e.g. "Kathmandu" |
| work_arrangement | Choice: On-site, Hybrid, Remote, Unknown (never guessed — Unknown when nothing in the listing determines it) |
| description | Full text **only** where reuse is permitted; otherwise a short factual summary |
| requirements | Free text / extracted list |
| required_skills | Comma-separated or JSON list of skills found in the listing |
| salary_min, salary_max | Decimal, nullable; salary_currency (e.g. NPR, USD) |
| application_url | URL the user clicks to apply (the source's own apply link) |
| original_job_url | Canonical URL of the listing on the source (used for dedup) |
| source_name | Denormalised source name for fast filtering |
| source_job_id | The source's own listing ID (used for dedup) |
| posted_date | Date, nullable — never confuse with the page's update date |
| deadline | Date, nullable — never default to today |
| collected_at | When this system first collected it |
| last_seen_at | Last sync that still saw the listing live |
| is_active | False when the source confirms removal/closure |
| is_expired | True when a confirmed deadline has passed |
| is_verified | True when a human or a second check confirmed the listing is real |
| created_at, updated_at | Auto timestamps |

Indexes: `(source_name, source_job_id)` unique together; index on
`normalized_title`, `company_name`, `location`, `posted_date`, `deadline`,
`is_active`. `original_job_url` unique.

### Source

| Field | Notes |
|---|---|
| id | Auto PK |
| source_name | e.g. "Himalayas" |
| base_url | e.g. https://himalayas.app/ |
| source_type | Choice: official_api, rss_feed, public_page, manual |
| collection_method | e.g. "Himalayas JSON API, search endpoint" |
| permission_status | Choice: Authorized, Public access permitted, Permission required, Prohibited, Unknown — must match `docs/source-inventory.md` |
| is_enabled | Only true when permission_status is Authorized or Public access permitted |
| collection_interval | Minutes between syncs (default 60; per-source policy overrides, e.g. Remotive max 4×/day → 360) |
| last_checked_at | Last sync attempt (success or failure) |
| last_successful_sync | Last sync that returned data |
| last_error | Last error message, if any |
| total_jobs_found | Running count from ScraperLog |
| total_jobs_added | Running count from ScraperLog |

**Guard:** `is_enabled` can never be true while `permission_status` is
Prohibited — enforce in `Source.clean()` and in the admin, not just in the UI.

### SavedJob

| Field | Notes |
|---|---|
| job | FK → Job (cascade delete is acceptable; bookmarks are personal) |
| saved_at | Auto timestamp |
| notes | Free text, personal |

Unique together: one bookmark per job (single-user app, no user model in v1).

### Application

| Field | Notes |
|---|---|
| job | FK → Job (keep the row even if the job expires) |
| application_status | Choice: Interested, Shortlisted, Applied, Interview, Rejected, Selected |
| applied_date | Date, nullable |
| notes | Free text |
| interview_date | DateTime, nullable |

### ScraperLog

One row per collection attempt, per source.

| Field | Notes |
|---|---|
| source | FK → Source |
| start_time, finish_time | Timestamps (duration = finish − start) |
| status | Choice: success, partial, failed, blocked, skipped |
| jobs_found | Listings returned by the source |
| jobs_added | New rows created |
| duplicates_found | Rows skipped as duplicates |
| errors | Count of errors during the run |
| error_message | First/primary error text (no secrets, no credentials) |

## 3. Normalization rules

Implemented in `backend/scrapers/normalizer.py`. Pure functions, unit-tested
with fixtures — never tested against live sites.

- **Title:** strip, collapse whitespace, keep original in `title`, store the
  cleaned lowercased form in `normalized_title`. Do not rewrite titles.
- **Category:** keyword rules over title + description, in three
  passes, in this order — Mobile App Development, QA & Testing,
  AI & Data, DevOps & Cloud, Cybersecurity & Networking, UI/UX &
  Graphic Design, Web Development, Software Development,
  Other IT Roles. Pass 1: a role phrase in the title (specific
  categories first, Software last, non-tech titles guarded out).
  Pass 2: the same role phrases restated in the first 300 characters
  of the description. Pass 3: a tech-stack word in the first 1500
  characters of the description, only for a generic tech title
  ("Developer", "Engineer", "Intern"). A title containing
  "developer" is not automatically software development; a title
  that names a role is never overridden by a passing mention in the
  description.
- **Experience level:** rules over title + requirements text, e.g. "intern"
  → Internship; "junior" → Junior; "0–1 years"/"fresher" → Fresher;
  "entry level" → Entry-level; explicit years (e.g. "5 years") → Experienced
  when ≥ 5, Mid-level for 2–4, Junior for 1–2. Store the original requirement
  text in `requirements`; if unclear, use Not specified — never label a job
  fresher-friendly just because it says "Developer".
- **Location:** map to a parent Nepal city (Kathmandu, Lalitpur,
  Bhaktapur, Pokhara, Butwal, Biratnagar, Chitwan, Dharan — Lalitpur
  and Bhaktapur are their own cities, not merged into Kathmandu), or
  Remote, or Unknown when missing / unclear / non-Nepal. The original
  text is kept in `original_location` and shown on the job details
  page; `location` holds only the filter value. Remote jobs are
  classified separately: `work_arrangement` = Remote, and the job
  counts as Nepal-eligible only when the listing confirms Nepal-based
  applicants can apply (or the role is worldwide with no restriction).
  Never assume an international remote vacancy accepts Nepal
  applicants.
- **Skills:** match description/requirements against a fixed skill vocabulary
  (Python, Django, FastAPI, React, Node.js, …); store only skills actually
  present in the text.
- **Salary:** parse only when the source states it; keep currency as stated.
- **Dates:** parse the source's posted date; never use the page's update date
  or today as a substitute.

## 4. Duplicate detection

Implemented in `backend/scrapers/deduplicator.py`, applied in this order
before any insert:

1. **Exact URL** — same canonical `original_job_url` → duplicate; update
   `last_seen_at` and any changed fields instead of inserting.
2. **Source ID** — same `(source_name, source_job_id)` → update the existing
   row.
3. **Normalized matching** — same normalized title + company + location, with
   similar description/requirements and a posted date within a few days →
   probable duplicate. Use conservative fuzzy matching (e.g. difflib ratio
   ≥ 0.9 on title + company) and never merge on title similarity alone.
4. **Cross-source duplicates** — same vacancy on two platforms: keep one
   primary Job row and store the other source links with it (a
   `JobSourceLink`-style record or a JSON list on the Job, decided in Phase 2;
   the dashboard shows the primary listing with "also on…" links).

## 5. Scraper architecture

One module per source, behind a common interface. No scraping logic in views,
no single mega-file.

```python
class BaseScraper:
    def fetch_jobs(self): ...      # one sync: returns raw listing payloads
    def parse_job(self, raw): ...  # raw payload -> dict of Job fields
    def normalize_job(self, data): ...  # via normalizer.py
    def validate_job(self, data): ...   # required fields, valid URLs, sane dates
    def collect(self): ...         # full run: fetch -> parse -> normalize ->
                                   #   validate -> dedup -> save -> log
```

Every scraper must: check the Source is enabled **and** permitted; respect
robots.txt and the source's stated limits; use a configurable request delay
(≥ 1s between requests, per-source policy where stated); use timeouts
(10s connect / 30s read); handle network errors with one conservative retry;
extract only available and permitted information; never bypass anti-bot,
CAPTCHA, auth, or rate limits; on a block, stop, record `status=blocked` in
ScraperLog, and disable the Source row pending review.

`source_registry.py` maps `Source.source_name` → scraper class, and refuses to
return a scraper for a Prohibited / Permission-required / Unknown source.

**Testing:** scrapers are tested with saved HTML/JSON fixtures and mock
responses only — never hit real sites in automated tests.

## 6. Scheduler design (APScheduler, separate process)

- `python manage.py run_scheduler` starts a `BackgroundScheduler` in its own
  process. It reads enabled Sources from the database, creates one job per
  source at that source's `collection_interval` (default 60 min; Remotive
  360 min; Himalayas/Jobicy once per hour per their guidance), and runs each
  scraper's `collect()`.
- **No overlapping runs:** `max_instances=1` per job plus a per-source lock
  (a `Source.is_syncing` flag or file lock) so a slow run never stacks.
- **No double scheduler on reload:** the scheduler runs only via the management
  command in its own process, never inside `runserver` — Django's autoreloader
  must never start it.
- **Retries:** one conservative retry for transient network errors only.
  Blocked/prohibited responses are never retried.
- **Expiry:** each run applies §8 rules (deadline passed → expired; listing
  gone from the source for N consecutive successful checks → inactive).
- **Status visible in the dashboard:** last sync time, next scheduled sync,
  per-source last error.
- Job definitions are rebuilt from the Source table on every start (no
  persistent job store — acceptable for a local personal app; document it).

## 7. API (Phase 4, Django REST Framework)

```
GET    /api/jobs/                    list, paginated, filtered, sorted
GET    /api/jobs/{id}/
GET    /api/jobs/search/?q=...
GET    /api/jobs/recent/
GET    /api/jobs/internships/
GET    /api/jobs/remote/
GET    /api/jobs/fresher/
GET    /api/jobs/expiring/
GET    /api/sources/
GET    /api/sources/{id}/
GET    /api/sources/logs/
POST   /api/sources/{id}/sync/      manual sync (runs collect() in a thread)
GET    /api/bookmarks/   POST /api/bookmarks/   DELETE /api/bookmarks/{id}/
GET    /api/applications/   POST /api/applications/
PATCH  /api/applications/{id}/      DELETE /api/applications/{id}/
GET    /api/meta/   filter lists derived from the backend (categories,
           locations, work arrangements, job types, experience levels,
           application/log statuses, collectable permissions,
           Nepali sources) — the frontend never hardcodes these
GET    /api/dashboard/statistics/   totals, added-today, active, internships,
                                    freshers, remote, saved, applied, last sync
```

Pagination (page size 20, max 100), filtering (category, job_type,
experience_level, location, work_arrangement, source, posted_date, deadline),
sorting (newest, oldest, deadline approaching, most relevant), validation and
meaningful error responses. Admin/destructive actions stay behind Django admin
/ local auth only. CORS allows only the local frontend origin.

## 8. Expiration management

- Confirmed deadline passed → `is_expired = True`.
- Source confirms the listing removed/closed → `is_active = False`.
- Source temporarily fails → do **not** mark its jobs expired.
- Listing missing from a source → only mark inactive after a configurable
  number of consecutive successful checks (default 3) without seeing it.
- Expired jobs are hidden by default, shown separately on request.
- Application rows are kept even when their job expires.

## 9. Frontend (Phase 5)

React + Vite + Tailwind. Minimalist: white/light-grey surfaces, dark text,
green primary accent, no gradients, no excessive animation. Pages: Dashboard
(stats + last sync + prominent search), Job Search (title/company/skill/
keyword search + combined filters), Job Cards (title, company, location, type,
experience, posted date, source, deadline, save, "View original"), Job
Details (full info + "Apply on Original Website"), Saved Jobs, Application
Tracker (status pipeline), Source Management (permission status, method, last
sync, totals, last error, enable/disable, manual sync — a Prohibited source
cannot be enabled), Scraper Logs.

Search relevance (weighted): exact title match > related title match >
required skills > description relevance > experience suitability. Sort: newest,
oldest, deadline approaching, most relevant. All listings come from the API —
never hardcode jobs, never fake listings.

## 10. Security and data quality

- Django ORM only (no raw SQL with user input); validate all extracted URLs
  (http/https only); sanitize scraped HTML before display; never execute
  scripts from scraped pages.
- Secrets in `.env` only; `.gitignore` covers `.env`, `*.sqlite3`, `.venv/`,
  `node_modules/`. Never commit the database (it holds personal notes).
- No credentials for external job sites are stored anywhere.
- Request timeouts on every fetch; errors logged without sensitive data.

## 11. Phases 2–8 with acceptance criteria

### Phase 2 — Backend
Build the Django project, all five models, admin, SQLite, migrations.
**Accept:** `migrate` runs clean; admin creates/edits all models; a Source
with `permission_status=Prohibited` cannot be enabled (model + admin guard).

### Phase 3 — Scraper engine
Base scraper, normalizer, deduplicator, registry, logging, error handling,
**one** authorized integration (Himalayas API), fixture-tested.
**Accept:** `collect()` on Himalayas with a saved fixture creates real Job
rows; duplicates on re-run update instead of duplicating; a blocked source
logs `blocked` and disables itself; no live site is hit by tests.

### Phase 4 — API
All endpoints in §7 with pagination, filtering, sorting, validation.
**Accept:** each endpoint returns correct data for fixture jobs; search
returns relevant results for "Python Developer" without unrelated roles;
bookmark/application CRUD works; sync endpoint triggers a collection run.

### Phase 5 — Frontend
Vite setup; all pages in §9; search + combined filters; job cards/details.
**Accept:** every page renders without console errors; search and filters
change the listed jobs; saved jobs and tracker persist via the API; no
hardcoded or fake listings anywhere.

### Phase 6 — Automation
Scheduler command, per-source intervals, manual Sync Now, expiration rules,
sync status in the dashboard.
**Accept:** scheduler runs sources on schedule in a separate process;
overlapping runs do not occur; a manual sync shows progress/result; expired
jobs are hidden by default; restart of the scheduler resumes cleanly.

### Phase 7 — Final testing
All pages, all endpoints, persistence, dedup, scheduler restart, Windows run.
**Accept:** the §18 test list in the master prompt passes (models,
validation, normalization, dedup exact + cross-source, search, filters,
expiration, API, scheduler, error handling, blocked-source handling);
the app runs on Windows with the three-terminal README steps.

### Phase 8 — Documentation
README (full Windows setup), requirements.txt, .env.example, .gitignore,
how to add a source, scraper architecture, source permissions/limitations.
**Accept:** a fresh clone on another Windows computer runs by following the
README alone.

## 12. Key decisions (Phase 1)

1. **Django 5.2 LTS** (pinned 5.2.20) — long support, matches the developer's
   existing Django experience; DRF 3.18.3.
2. **SQLite now, PostgreSQL-ready** — models use only ORM features that
   migrate cleanly; `DATABASE_URL` switch in settings.
3. **13 of 19 investigated sources collect** (9 Authorized + 4 Public access
   permitted). The app is useful with few reliable sources rather than many
   forbidden ones.
4. **First integration: Himalayas API** — best docs, country filter,
   `expiryDate`; Remote OK is the simplest fallback.
5. **Nepali sources are the 8 portals** JobsNepal, InternSathi, F3 Jobs,
   Merojob, Kumari Job, JobAxle, Mero Rojgari, SathiJob (single source of
   truth: `jobs.models.NEPALI_SOURCE_NAMES`, exposed via the API — never
   hardcoded in the frontend). F3 Jobs has no working scraper (its job
   pages 404 to automated fetches), so it collects nothing for now.
6. **No Docker/Redis/Celery** — APScheduler in a separate local process.
7. **Playwright only if an authorized source needs JS** — none of the
   Authorized sources does (all are API/RSS).
8. **Attribution is a licence condition, not a courtesy** — Remote OK,
   We Work Remotely, Himalayas, Jobicy, and Remotive all require link-back /
   credit; the Job Details page and API responses must carry it.
9. **Manual entry is a first-class source type** — for Prohibited and
   Permission-required sources, a human may still note a listing by hand.
