# Nepal IT Job Finder

A local, personal-use web application that automatically discovers, collects, and displays IT job vacancies and internships from multiple job websites and company career pages in Nepal — in one dashboard, so you don't have to visit every site every day.

Runs on your own computer. No public hosting. No fake listings: every job shown comes from the local database, collected from a permitted source.

## Stack

| Part | Technology |
| --- | --- |
| Frontend | React + Vite + Tailwind CSS, Axios, Lucide React |
| Backend | Python 3.12, Django 5.2 (LTS), Django REST Framework |
| Database | SQLite now, designed to migrate to PostgreSQL later |
| Collection | requests, BeautifulSoup4, feedparser (Playwright only when a permitted source needs JS rendering) |
| Automation | APScheduler, as a separate local process (`python manage.py run_scheduler`) |

No Docker, Redis, or Celery in the initial version.

## Source-permission policy

This is the most important rule of the project:

- **Official APIs first, then official RSS/Atom feeds, then public pages where automated access is permitted.**
- Never bypass authentication, CAPTCHAs, anti-bot measures, rate limits, or access restrictions.
- If a source prohibits automated collection, it is marked **Prohibited** in `docs/source-inventory.md` and its scraper stays disabled — no exceptions, even if the listings are publicly visible.
- If a source cannot be verified, it is marked **Unknown** until it is checked.
- Do not invent API endpoints or RSS feeds. Every collection method in the inventory was verified live.

See [`docs/source-inventory.md`](docs/source-inventory.md) for the per-source verdicts and [`docs/architecture.md`](docs/architecture.md) for the design.

## Project layout

```
nepal-it-job-finder/
├── README.md
├── requirements.txt
├── .env.example
├── backend/            # Django project (Phase 2) + scrapers/ (Phase 3) + API (Phase 4)
├── frontend/           # React + Vite + Tailwind app (Phase 5)
└── docs/
    ├── source-inventory.md   # Phase 1: permission verdicts for all 16 sources
    └── architecture.md       # Phase 1: data models, scraper design, scheduler, phases
```

## Windows setup (outline)

Full steps land in this README in Phase 8. The short version:

```bat
:: 1. Clone the repo and enter it
git clone https://github.com/<you>/nepal-it-job-finder.git
cd nepal-it-job-finder

:: 2. Backend (Terminal 1)
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
copy .env.example .env
cd backend
python manage.py migrate
python manage.py createsuperuser
python manage.py runserver

:: 3. Frontend (Terminal 2)
cd frontend
npm install
npm run dev

:: 4. Scheduler (Terminal 3)
cd backend
.venv\Scripts\activate
python manage.py run_scheduler
```

Prerequisites: Python 3.12+, Node.js 20+ (npm included), Git.

## Development phases

1. **Phase 1 — Inspection & planning** (this repo now): source-permission inventory, architecture plan, scaffold.
2. Phase 2 — Backend: Django project, models, admin, SQLite, migrations.
3. Phase 3 — Scraper engine: base scraper, normalization, dedup, one authorized source, fixture-tested.
4. Phase 4 — API: Django REST Framework endpoints (jobs, sources, bookmarks, applications, dashboard).
5. Phase 5 — Frontend: React + Vite dashboard, search, filters, job cards, tracker, source management, logs.
6. Phase 6 — Automation: APScheduler, manual sync, expiration management.
7. Phase 7 — Final testing: pages, API, persistence, dedup, scheduler restart, Windows run.
8. Phase 8 — Documentation: README, requirements, .env.example, .gitignore, how to add a source.

A phase is not complete until its acceptance tests pass (see `docs/architecture.md`).

## Rules

- No fake job listings anywhere. No hardcoded jobs in the frontend.
- Never commit the SQLite database (`.sqlite3`) or secrets (`.env`) — see `.gitignore`.
- Every scraper is independent, one module per source, behind the common interface in `backend/scrapers/`.
- Respect each source's crawl rules, delays, and rate limits. If a source blocks us, stop and log the reason.
