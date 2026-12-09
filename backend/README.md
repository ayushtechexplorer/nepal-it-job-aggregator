# backend/ — Django API, collection engine, and scheduler

This is the backend of Nepal IT Job Finder: a Django + Django REST Framework
API that serves the jobs, plus the scrapers that collect them and the
scheduler that runs collection every hour.

```
backend/
    manage.py
    config/              # Django project: settings.py, urls.py, wsgi.py, asgi.py
    jobs/                # App: Job, Source, SavedJob, Application, ScraperLog
                         # models + admin + tests, plus the `collect_jobs`
                         # management command
    api/                 # DRF viewsets, serializers, filters
    scrapers/            # collection engine
        __init__.py
        base_scraper.py      # common interface + guards + logging
        source_registry.py   # maps Source rows to scraper classes
        normalizer.py        # title/category/experience/location/skills
        deduplicator.py      # exact URL -> source ID -> fuzzy matching
        sources/             # one module per source (13 sources)
    scheduler/           # APScheduler setup + `run_scheduler` command
    db.sqlite3           # Local database — NEVER committed (see .gitignore)
```

## Run it

```bat
cd backend
..\.venv\Scripts\activate
python manage.py migrate
python manage.py runserver
```

Admin is at http://127.0.0.1:8000/admin/ (create a superuser first with
`python manage.py createsuperuser`).

The backend also serves the frontend page: open http://127.0.0.1:8000
once `runserver` is up.

## Collect jobs

```bat
python manage.py collect_jobs --source himalayas --max-jobs 20 --max-pages 1
python manage.py collect_jobs --source himalayas --dry-run
python manage.py run_scheduler --once
```

Any enabled source can be collected the same way — replace `himalayas`
with the source name (`merojob`, `kumarijob`, `sathijob`, `remoteok`, ...).
The scheduler collects every enabled source about once an hour on its own.

## Tests

```bat
python manage.py test jobs api scheduler
```

368 tests, all passing. Tests never hit live sites; they use saved fixtures
and mocked responses.

## Rules

Only sources with verdict Authorized or Public access permitted may be
collected. A Prohibited source can never be enabled (enforced in the Source
model, the registry, and the base scraper — not just the UI).
