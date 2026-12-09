# Adding a job source

A new source is added in five steps. **Do the inventory check first — no code
before a verdict.** A source that has not been checked stays disabled.

## Step 0 — Check permission first

Before writing any code, verify the source live:

1. Fetch `https://<source>/robots.txt` — note what it allows and disallows.
2. Open the terms-of-service page — look for a scraping/automation clause.
3. Look for an official API or RSS/Atom feed (docs page, developer page).
4. Note the rate limits the source states, if any.

Record everything in [`docs/source-inventory.md`](source-inventory.md) with the
URLs you opened and short quotes of the relevant terms. Give the source one
verdict:

| Verdict | Meaning | Can it be collected? |
| --- | --- | --- |
| Authorized | Official API/feed with permission in its terms | Yes |
| Public access permitted | robots.txt/terms allow crawling, no ban found | Yes, gently |
| Permission required | Needs written permission first | No — ask first, then re-check |
| Prohibited | Terms or robots.txt ban automated collection | No, never |
| Unknown | Could not be verified | No — check again later |

Only **Authorized** or **Public access permitted** may be collected. If the
verdict is Permission required, email the source first (contacts are in the
inventory — JobsNepal: info@jobsnepal.com, InternSathi: info@internsathi.com)
and wait for a written yes. If it is Prohibited, stop here: the only
supported path for that source is a human noting a listing by hand.

**Next candidate already in the inventory:** F3 Jobs (verify the
`/jobs` page renders first — its individual job fields were never verified
and its job pages 404 to automated fetches, so no scraper exists yet).
Every other collectable source in the inventory already has a scraper.
See [`docs/source-inventory.md`](source-inventory.md) § "Phase 3
shortlist" for the order and the caveats.

## Step 1 — Write the scraper module

Create `backend/scrapers/sources/<name>.py` (lowercase file name). It
subclasses `BaseScraper` (`backend/scrapers/base_scraper.py`) and sets these
class attributes:

```python
from scrapers.base_scraper import BaseScraper
from scrapers.source_registry import register


@register("Example Jobs")
class ExampleJobsScraper(BaseScraper):
    source_name = "Example Jobs"          # exact display name
    source_type = "official_api"          # official_api | rss_feed | public_page
    base_url = "https://example.com/"
    collection_method = "Example Jobs JSON API"   # short, honest description
    permission_status = "Authorized"      # MUST match the inventory verdict
    attribution = "Job data provided by Example Jobs"
    attribution_url = "https://example.com/jobs"
```

Then implement the two methods only the subclass must provide:

```python
def fetch_jobs(self):
    """One sync: return raw listing payloads from the source."""
    # Use the inherited request helper — it applies the timeout
    # (10s connect / 30s read), the ≥1s delay between requests, and
    # one retry for transient errors only. Never call requests
    # directly, and never lower the delay below the source's stated
    # limit (or below 1s when the source states none).
    ...

def parse_job(self, raw):
    """Raw payload -> dict of Job fields (unnormalized)."""
    # Return only fields the source actually provides. Never invent
    # salary, deadlines, experience, or skills. A missing field stays
    # missing (None / empty) — the normalizer and the model handle it.
    return {
        "title": ...,
        "company_name": ...,
        "description": ...,
        "requirements": ...,
        "application_url": ...,     # the source's own apply link
        "original_job_url": ...,    # canonical listing URL (dedup key)
        "source_job_id": ...,       # the source's own listing id
        "posted_date": ...,         # the source's posted date, never today
        "deadline": ...,            # only if the source states one
        "salary_min": ..., "salary_max": ..., "salary_currency": ...,
        "employment_type": ...,     # e.g. "Full-time", "Internship"
        "seniority": ...,           # raw seniority text, if the source has it
    }
```

Everything else is inherited from `BaseScraper` — do not re-implement it:

- `normalize_job()` applies `scrapers/normalizer.py` (title cleanup, category,
  experience level, job type, work arrangement, skills, salary, dates).
- `validate_job()` checks required fields, valid http/https URLs, sane dates.
- `collect()` runs the whole pipeline: fetch → parse → normalize → validate
  → dedup → save → log. It also checks the Source row is enabled **and**
  permitted before doing anything, and writes a `ScraperLog` row.

If the source needs special handling (a list where the API returns a string,
an odd date format), handle it inside `parse_job` — that is the one place
source-specific quirks belong. See `backend/scrapers/sources/himalayas.py`
for a worked example: it uses the search endpoint with `country=NP`, skips
listings whose location restrictions exclude Nepal, and treats the API's
`guid` (a full job-page URL) as the dedup id.

## Step 2 — Register the scraper

The `@register("Name")` decorator in step 1 adds the class to the registry.
Then add its import to the bottom of `backend/scrapers/source_registry.py`,
next to the existing `himalayas` import:

```python
from scrapers.sources import example_jobs  # noqa: E402,F401
from scrapers.sources import himalayas  # noqa: E402,F401
```

Name matching is case-insensitive (`"example jobs"` finds `"Example Jobs"`).
The registry refuses to return a scraper for a Prohibited,
Permission-required, or Unknown source, or for a disabled Source row — the
guard lives in the model, the registry, and the base scraper, not just the UI.

## Step 3 — Write fixture tests

Never hit the live site in automated tests. Save a small, real sample of the
source's response in `backend/jobs/tests/fixtures/<name>_sample.json`
(trim it to a few listings; remove anything personal). Then write
`backend/jobs/tests/test_<name>.py` covering:

- `parse_job` maps the source's fields to Job fields correctly.
- Normalization classifies the category and experience level correctly.
- An invalid listing (missing title, bad URL) is skipped, not saved.
- A second run over the same fixture adds 0 jobs and counts duplicates.
- A blocked response (HTTP 403/429) logs `status=blocked` and disables the
  source pending review.

Run the tests before going further:

```bat
cd backend
..\.venv\Scripts\python.exe manage.py test jobs api scheduler
```

## Step 4 — Try it for real, carefully

```bat
cd backend
python manage.py collect_jobs --source <name> --dry-run
python manage.py collect_jobs --source <name> --fixture jobs\tests\fixtures\<name>_sample.json
python manage.py collect_jobs --source <name> --max-jobs 20 --max-pages 1
```

Check the results in the Django admin (Jobs and Scraper Logs) or the app:
the jobs look right, the source credit shows on the Job Details page, and the
log row says `success` with the right found/added/duplicates counts. If the
source blocks the request, stop — the run is logged as `blocked` and the
source is disabled pending review. Do not retry aggressively.

## Step 5 — Enable it and commit

- The Source row is auto-created on the first successful `collect_jobs` run,
  but only when the scraper's `permission_status` allows collection. Or
  create it in the Django admin with the verdict from the inventory.
- If the source is a Nepali portal, add its exact `source_name` to
  `NEPALI_SOURCE_NAMES` in `backend/jobs/models.py` — that set is the
  single source of truth for the frontend's "Nepali companies only"
  toggle (exposed via `Source.is_nepali` and `GET /api/meta/`). Never
  hardcode the list in the frontend: a hardcoded copy hid three
  sources in Dec 2026. If it is not Nepali, nothing else needs the
  list.
- Set `collection_interval` in minutes per the source's stated limits
  (default 60; Remotive is 360 because its terms allow at most 4 runs a
  day). The scheduler picks the change up within 10 minutes — no restart
  needed.
- Commit the inventory update **and** the code in the same commit, so the
  verdict and the scraper can never drift apart.

## Checklist

- [ ] Inventory entry written, with evidence (robots.txt, terms, API/RSS docs)
- [ ] Verdict is Authorized or Public access permitted
- [ ] Scraper module created, registered, and imported in the registry
- [ ] Fixture tests written and passing (no live sites in tests)
- [ ] Dry run, fixture run, and one small live run all verified
- [ ] Nepali portal? Added to `NEPALI_SOURCE_NAMES` in `backend/jobs/models.py`
- [ ] Attribution shows where the source's terms require it
- [ ] `collection_interval` set per the source's stated limits
- [ ] Full test suite green, `manage.py check` clean
