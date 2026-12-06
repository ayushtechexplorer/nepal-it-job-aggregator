# backend/ — Django project (built in Phase 2)

Planned layout (do not create code until Phase 2):

```
backend/
    manage.py
    config/              # Django project: settings.py, urls.py, wsgi.py, asgi.py
    jobs/                # App: Job, Source, SavedJob, Application, ScraperLog models + admin
    api/                 # App: Django REST Framework viewsets, serializers, filters
    scrapers/            # Phase 3: collection engine (no code yet)
        __init__.py
        base_scraper.py
        source_registry.py
        normalizer.py
        deduplicator.py
        sources/         # one module per source, e.g. remotive.py, remoteok.py
            __init__.py
    scheduler/           # Phase 6: APScheduler setup + `run_scheduler` management command
    db.sqlite3           # Local database — NEVER committed (see .gitignore)
```

Rules: no scraper code, models, or API code in Phase 1 — scaffold only.
