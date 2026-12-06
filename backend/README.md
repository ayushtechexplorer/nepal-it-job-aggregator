# backend/ — Django project (Phase 2 done)

```
backend/
    manage.py
    config/              # Django project: settings.py, urls.py, wsgi.py, asgi.py
    jobs/                # App: Job, Source, SavedJob, Application, ScraperLog
                         # models + admin + tests (32 tests passing)
    api/                 # Phase 4: DRF viewsets, serializers, filters
    scrapers/            # Phase 3: collection engine (no code yet)
        __init__.py
        base_scraper.py
        source_registry.py
        normalizer.py
        deduplicator.py
        sources/         # one module per source, e.g. himalayas.py
            __init__.py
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

Admin is at http://127.0.0.1:8000/admin/ (create a superuser first with
`python manage.py createsuperuser`).

Rules: no scraper code, API code, or scheduler code in Phase 2 — those are
Phases 3, 4, and 6. A Prohibited source can never be enabled (enforced in
the Source model, not just the UI).
