# Scraper architecture

How the collection engine fits together: the pieces, the data flow, and the
guards. For the design decisions behind it, see
[`docs/architecture.md`](architecture.md) §5–§6; for the permission rules,
see [`docs/source-permissions.md`](source-permissions.md).

## The pieces

```
backend/scrapers/
├── base_scraper.py      # BaseScraper: the common interface + shared behaviour
├── source_registry.py   # @register decorator; maps Source rows to scrapers
├── normalizer.py        # title / category / experience / location rules
├── deduplicator.py      # exact URL -> source ID -> fuzzy matching
└── sources/
    ├── __init__.py
    └── himalayas.py     # the one live integration (official JSON API)
```

Plus the two callers that drive a collection run:

```
backend/jobs/management/commands/collect_jobs.py   # manual: python manage.py collect_jobs
backend/scheduler/runner.py                        # automatic: run_scheduler ticks
backend/api/views.py                               # manual: POST /api/sources/{id}/sync/
```

And the models the engine writes to (`backend/jobs/models.py`): `Job`,
`Source`, `ScraperLog`.

## Data flow — one collection run

```
Source row (enabled + permitted?)
        │
        ▼
source_registry.get_scraper(source)   — refuses Prohibited /
│                                       Permission-required / Unknown /
│                                       disabled sources, or unregistered names
        ▼
BaseScraper.collect()
        │
        ├─► fetch_jobs()              — subclass: return raw payloads
        │     (inherited request helper: 10s connect / 30s read timeout,
        │      ≥1s delay between requests, 1 retry for transient errors)
        │
        ├─► parse_job(raw)            — subclass: raw payload -> Job fields
        │
        ├─► normalize_job(data)       — inherited: normalizer.py
        │     title cleanup, category, experience level, job type,
        │     work arrangement, skills, salary, dates
        │
        ├─► validate_job(data)        — inherited: required fields present,
        │     URLs are http/https, dates are sane. Bad listings are
        │     skipped and counted, never saved.
        │
        ├─► deduplicator              — exact URL -> (source, source_job_id)
        │     -> fuzzy title+company+location. Duplicates update the
        │     existing row (last_seen_at, changed fields) instead of
        │     inserting. Cross-source duplicates are stored once, with the
        │     other source links in Job.other_source_links.
        │
        ├─► save                      — new Job rows (dry-run writes nothing)
        │
        └─► ScraperLog row            — status, jobs_found, jobs_added,
              duplicates_found, errors, error_message, duration
```

`collect()` returns a result dict with those counts; every caller (the
command, the scheduler, the API sync endpoint) reports the same numbers,
so a run looks identical wherever it was started from.

## BaseScraper — the interface

Subclasses set class attributes and implement two methods. Everything else
is inherited.

| Class attribute | Meaning |
| --- | --- |
| `source_name` | Exact display name, e.g. `"Himalayas"` |
| `source_type` | `official_api` / `rss_feed` / `public_page` / `manual` |
| `base_url` | The source's home page |
| `collection_method` | Short honest description, e.g. `"Himalayas JSON API, search endpoint"` |
| `permission_status` | Verdict from the inventory — `collect_jobs` only auto-creates a Source row when this allows collection |
| `attribution` / `attribution_url` | Visible credit the source's terms require (a licence condition, not a courtesy) |
| `request_delay` / `max_retries` | Defaults 1.0s / 1 — raise the delay when the source states a limit |

| Method | Who implements it |
| --- | --- |
| `fetch_jobs()` | Subclass — return raw listing payloads |
| `parse_job(raw)` | Subclass — raw payload → dict of Job fields |
| `normalize_job(data)` | Inherited — applies `normalizer.py` |
| `validate_job(data)` | Inherited — required fields, URLs, dates |
| `collect()` | Inherited — the full pipeline + logging |

Shared behaviour in `BaseScraper`:

- **User-Agent** identifies the app honestly:
  `NepalITJobFinder/0.1 (local personal job aggregator; collects only
  from permitted sources)`.
- **Timeouts:** 10s connect / 30s read on every request.
- **Delay:** at least 1 second between requests (more when the source
  states a limit).
- **Retry:** one conservative retry for transient network errors only.
  A blocked or prohibited response is never retried.
- **Block handling:** on a block (HTTP 403/429, robots.txt, CAPTCHA), the
  run stops, the log records `status=blocked`, and the Source row is
  disabled pending review.

Exceptions: `BlockedError`, `InvalidJobError`, `SourceNotCollectable`,
`SourceDisabled`, `SourceNotRegistered` — all subclass `ScraperError`.

## normalizer.py — pure functions, fixture-tested

- **Title:** strip, collapse whitespace, keep the original in `title`,
  store the cleaned lowercased form in `normalized_title`. Titles are
  never rewritten.
- **Category:** keyword rules over title + description, in three
  passes — (1) a role phrase in the title, specific categories
  first, Software Development last, non-tech titles guarded out;
  (2) the same role phrases restated in the first 300 characters of
  the description; (3) a tech-stack word in the first 1500
  characters, only for a generic tech title. A title containing
  "developer" is not automatically software development; a title
  that names a role is never overridden by a passing mention in the
  description.
- **Experience level:** rules over title + requirements text — "intern" →
  Internship, "junior" → Junior, "0–1 years"/"fresher" → Fresher, "entry
  level" → Entry-level, explicit years (≥5 → Experienced, 2–4 → Mid-level,
  1–2 → Junior). If unclear, Not specified — never label a job
  fresher-friendly just because it says "Developer".
- **Location:** maps to Kathmandu, Lalitpur, Bhaktapur, Pokhara, Butwal,
  Biratnagar, Chitwan, Dharan, Nepal - Other, or keeps the raw text.
  Remote jobs are classified separately (`work_arrangement` = Remote), and a
  remote job counts as Nepal-eligible only when the listing confirms
  Nepal-based applicants can apply.
- **Skills:** matched against a fixed vocabulary (Python, Django, FastAPI,
  React, Node.js, …); only skills actually present in the text are stored.
- **Salary / dates:** parsed only when the source states them; the posted
  date is the source's posted date, never the page's update date or today.

## deduplicator.py — three checks, in order

1. **Exact URL** — same canonical `original_job_url` → duplicate; update
   `last_seen_at` and changed fields instead of inserting.
2. **Source ID** — same `(source_name, source_job_id)` → update the
   existing row.
3. **Normalized matching** — same normalized title + company + location,
   with similar description/requirements and a posted date within a few
   days → probable duplicate. Conservative fuzzy matching (difflib ratio
   ≥ 0.9 on title + company); never merge on title similarity alone.
4. **Cross-source duplicates** — the same vacancy on two platforms is kept
   as one primary Job row, with the other source links in
   `Job.other_source_links` (JSON list). The dashboard shows the primary
   listing with "also on…" links.

## source_registry.py — the map and the guard

```python
@register("Himalayas")          # decorator on the scraper class
class HimalayasScraper(BaseScraper): ...
```

- `get_scraper(source)` returns an instance after the permission guards:
  it refuses Prohibited / Permission-required / Unknown sources, disabled
  Source rows, and unregistered names.
- `get_scraper_class(name)` looks a class up by name (case-insensitive).
- `registered_sources()` lists the names with an implementation.
- The registry imports live at the bottom of the file (`from
  scrapers.sources import himalayas`) — a new source adds its import
  there, next to the existing ones.

## Who starts a run

| Trigger | How | Overlap protection |
| --- | --- | --- |
| Scheduler | `python manage.py run_scheduler` — one APScheduler job per enabled source at its `collection_interval` (default 60 min), plus a reconcile job every 10 min that re-reads the Source table | `max_instances=1`, single-worker executor, per-source DB lock |
| Manual command | `python manage.py collect_jobs --source himalayas [--max-jobs N] [--max-pages N] [--dry-run] [--fixture file]` | Same per-source DB lock |
| Sync Now button | `POST /api/sources/{id}/sync/` — runs the collector in a worker thread, returns the ScraperLog row (202 if still running after 180s) | Same per-source DB lock — a manual sync and a scheduled run for the same source never overlap, even across processes |

The per-source lock lives in `backend/scheduler/locks.py` and is shared by
all three triggers. A second `run_scheduler` process that finds the first
one's lock refuses to start.

## Expiry — applied after successful runs

In `backend/scheduler/expiry.py`, after a successful or partial run:

- **Deadline expiry** — a confirmed deadline that has passed marks the job
  expired (`Job.refresh_expiry_status()`; it also un-expires a listing
  whose deadline was extended).
- **Disappeared listings** — a job its source no longer returns counts as
  unavailable only after `JOB_MISSING_CHECKS_BEFORE_INACTIVE` consecutive
  successful checks without seeing it (default 3, set in `.env`). The
  counter lives on `Job.missed_checks`. The sweep runs only after a
  complete run — a bounded page walk cannot prove a listing is gone, so it
  never triggers the sweep.
- **A source that temporarily fails expires nothing** — the sweep runs only
  after a successful/partial run.
- Application rows are kept even when their job expires — nothing here
  deletes jobs or applications.

## Attribution — where the credit goes

Each scraper declares `attribution` and `attribution_url`. The Job Details
page and the API responses carry the credit where the source's terms require
it, and `collect_jobs` prints it at the start of a run. See
[`docs/source-permissions.md`](source-permissions.md) for the per-source
conditions.

## Testing the engine

- Scraper tests use saved fixtures and mocked responses only — never live
  sites in automated tests (`backend/jobs/tests/`, fixtures in
  `backend/jobs/tests/fixtures/`).
- The live check is a deliberate, one-off manual run:
  `collect_jobs --source <name> --max-jobs 20 --max-pages 1`, then verify
  the jobs and the ScraperLog row in the admin.
- The frontend has its own checks: `npm run verify` (jsdom render +
  interaction checks) and `frontend/verify_frontend.py` (Playwright, for
  Windows with a real Chromium).
