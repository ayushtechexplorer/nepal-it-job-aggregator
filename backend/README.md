# backend/ — Django project (Phases 2–3 done)

```
backend/
    manage.py
    config/              # Django project: settings.py, urls.py, wsgi.py, asgi.py
    jobs/                # App: Job, Source, SavedJob, Application, ScraperLog
                         # models + admin + tests, plus the `collect_jobs`
                         # management command
    api/                 # Phase 4: DRF viewsets, serializers, filters
    scrapers/            # Phase 3: collection engine
        __init__.py
        base_scraper.py      # common interface + guards + logging
        source_registry.py   # maps Source rows to scraper classes
        normalizer.py        # title/category/experience/location/skills
        deduplicator.py      # exact URL -> source ID -> fuzzy matching
        sources/             # one module per source (Himalayas only, for now)
            __init__.py
            himalayas.py     # official JSON API, attribution required
    scheduler/           # Phase 6: APScheduler setup + `run_scheduler` command
    db.sqlite3           # Local database — NEVER committed (see .gitignore)
```

Run it:

```bat
cd backend
..\.venv\Scripts\activate
python manage.py migrate
python manage.py runserver
```

Collect jobs (Himalayas only in Phase 3):

```bat
python manage.py collect_jobs --source himalayas --max-jobs 20 --max-pages 1
python manage.py collect_jobs --source himalayas --dry-run
python manage.py collect_jobs --source himalayas --fixture jobs\tests\fixtures\himalayas_sample.json
```

Admin is at http://127.0.0.1:8000/admin/ (create a superuser first with
`python manage.py createsuperuser`).

Rules: only sources with verdict Authorized or Public access permitted in
`docs/source-inventory.md` may be collected. A Prohibited source can
never be enabled (enforced in the Source model, the registry, and the
base scraper — not just the UI). Tests never hit live sites; they use
saved fixtures and mocked responses.
