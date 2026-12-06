# Nepal IT Job Finder

A local, personal-use web application that automatically discovers, collects, and displays IT job vacancies and internships from multiple job websites in Nepal — in one dashboard, so you don't have to visit every site every day.

Runs on your own computer. No public hosting. No fake listings: every job shown comes from the local database, collected from a source that permits automated collection.

**Status: all 8 phases complete.** 198 backend tests passing. 50 real jobs collected from the first live source (Himalayas API). See [docs/architecture.md](docs/architecture.md) for the design.

## Quick start

If you already did the one-time setup below, just double-click **`start.bat`** in the repo root. It opens three windows — backend, frontend, scheduler — and the app opens at http://localhost:5173.

To stop everything, close the three windows (or press Ctrl+C in each).

## Prerequisites

Install these once, before anything else:

| Tool | Version | Where | Check it worked |
| --- | --- | --- | --- |
| Python | 3.12 or newer | https://www.python.org/downloads/ — tick **"Add Python to PATH"** during install | `python --version` |
| Node.js | 20 or newer (LTS) | https://nodejs.org/ — the LTS download includes npm | `node --version` and `npm --version` |
| Git | any recent version | https://git-scm.com/downloads | `git --version` |

If `python` is not found after installing, close the terminal and open a new one, or tick the PATH box and reinstall. On Windows, `python` and `py` both work; this guide uses `python`.

## Setup (first time only)

### 1. Clone the repository

```bat
git clone https://github.com/<you>/nepal-it-job-finder.git
cd nepal-it-job-finder
```

Replace `<you>` with your GitHub username (or the account that owns the fork).

### 2. Backend — create the virtual environment and install dependencies

From the repo root:

```bat
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
```

You should see `(.venv)` at the start of the prompt. The virtual environment keeps this project's Python packages separate from everything else on your computer.

### 3. Backend — set your secrets

```bat
copy .env.example .env
```

Then open `.env` in a text editor and set a real secret key:

```bat
python -c "from django.core.management.utils import get_random_secret_key; print(get_random_secret_key())"
```

Copy the printed key into `DJANGO_SECRET_KEY` in `.env`. Never commit `.env` — it is in `.gitignore` and must stay out of GitHub.

The defaults in `.env.example` already work for local use: SQLite database (`DATABASE_URL=sqlite:///db.sqlite3`), timezone `Asia/Kathmandu`, frontend origin `http://localhost:5173`.

### 4. Backend — create the database and an admin account

Still in the repo root, with the virtual environment active:

```bat
cd backend
python manage.py migrate
python manage.py createsuperuser
```

`migrate` creates the database file (`backend/db.sqlite3`) and all tables. `createsuperuser` asks for a username, email, and password — this is your Django admin login. The database file is yours alone; never commit it.

### 5. Frontend — install dependencies

From the repo root, in a **second** terminal:

```bat
cd frontend
npm install
```

This downloads React, Vite, Tailwind, Axios, and Lucide React into `frontend/node_modules/` (gitignored, never committed).

## Running the app (three terminals)

Keep three terminals open while you use the app. Or run `start.bat` instead — it does the same thing.

| Terminal | What runs | Command (from the repo root) | Address |
| --- | --- | --- | --- |
| 1 — Backend | Django API + admin | `cd backend` then `python manage.py runserver` | http://127.0.0.1:8000 |
| 2 — Frontend | React + Vite dev server | `cd frontend` then `npm run dev` | http://localhost:5173 |
| 3 — Scheduler | Automatic collection (APScheduler) | `cd backend` then `python manage.py run_scheduler` | — (no web page) |

Notes:

- Activate the virtual environment (`.venv\Scripts\activate`) in terminals 1 and 3 before running the Python commands. Terminal 2 needs only Node/npm.
- Open the app at **http://localhost:5173**. The admin panel is at **http://127.0.0.1:8000/admin/** (log in with the superuser from step 4).
- The scheduler is a **separate process** — it never starts with `runserver`, and starting a second scheduler refuses with "Another scheduler is already running". That is on purpose: two schedulers would collect the same jobs twice.
- The scheduler reads the Source table every 10 minutes, so enabling a source or changing its interval takes effect without restarting it.

## First collection — get jobs into the dashboard

On a fresh database there are no jobs yet. Two ways to collect:

**Option A — the Sync Now button (easiest).** Open the Sources page in the app, find **Himalayas**, and click **Sync Now**. The run takes a few seconds; the dashboard fills with jobs.

**Option B — the command line.** From the repo root, with the virtual environment active:

```bat
cd backend
python manage.py collect_jobs --source himalayas --max-jobs 20 --max-pages 1
```

Useful variations:

```bat
python manage.py collect_jobs --source himalayas --dry-run     :: parses and validates, writes nothing
python manage.py collect_jobs --source himalayas --fixture jobs\tests\fixtures\himalayas_sample.json   :: tests parsing without the network
python manage.py run_scheduler --once                          :: one scheduled tick for every enabled source, then exits
python manage.py run_scheduler --once --source himalayas       :: one tick for one source only
```

## How to use the app

- **Dashboard** — total jobs, new today, internships, fresher and remote counts, last sync time, and the jobs closing soon.
- **Search** — search by title, company, skills, or keywords, with filters for category, job type, experience level, location, work arrangement, source, posting date, and deadline. Several filters work at once.
- **Job details** — full description, skills, experience, salary (only when the source states it), deadline, and the source it came from. **Apply on Original Website** opens the source's own listing — applications always happen on the original site, never here.
- **Saved Jobs** — bookmark jobs to look at later, with personal notes.
- **Applications** — track each application: Interested, Shortlisted, Applied, Interview, Rejected, Selected, with applied date, notes, and interview date.
- **Sources** — every source with its permission status, collection method, last sync, total jobs, last error, and next scheduled sync. Enable/disable and Sync Now live here. A Prohibited source can never be enabled.
- **Scraper Logs** — every collection run: jobs found, jobs added, duplicates skipped, errors, and how long it took.

## Source-permission policy

This is the most important rule of the project:

- **Official APIs first, then official RSS/Atom feeds, then public pages where automated access is permitted.**
- Never bypass authentication, CAPTCHAs, anti-bot measures, rate limits, or access restrictions.
- If a source prohibits automated collection, it is marked **Prohibited** and its scraper stays disabled — no exceptions, even if the listings are publicly visible.
- If a source cannot be verified, it is marked **Unknown** until it is checked.
- Do not invent API endpoints or RSS feeds. Every collection method was verified live.

**Only 7 of the 16 investigated sources are collectable.** The live source right now is Himalayas (official JSON API). See [docs/source-inventory.md](docs/source-inventory.md) for every verdict with evidence, and [docs/source-permissions.md](docs/source-permissions.md) for attribution and rate-limit rules.

## Project layout

```
nepal-it-job-finder/
├── README.md                  # this file
├── requirements.txt           # backend dependencies (pinned)
├── .env.example               # copy to .env and fill in
├── start.bat                  # Windows launcher: backend + frontend + scheduler
├── backend/
│   ├── manage.py
│   ├── config/                # settings.py, urls.py, wsgi.py, asgi.py
│   ├── jobs/                  # Job, Source, SavedJob, Application, ScraperLog
│   │                          # models + admin + tests + collect_jobs command
│   ├── api/                   # DRF endpoints: jobs, sources, bookmarks,
│   │                          # applications, dashboard statistics
│   ├── scrapers/              # collection engine: base scraper, normalizer,
│   │                          # deduplicator, registry, sources/himalayas.py
│   ├── scheduler/             # APScheduler + run_scheduler command
│   └── db.sqlite3             # local database — never committed
├── frontend/
│   ├── package.json           # react, vite, tailwindcss, axios, lucide-react
│   ├── vite.config.js         # dev server on :5173, /api proxy to :8000
│   └── src/                   # pages, components, API client
└── docs/
    ├── source-inventory.md    # permission verdicts for all 16 sources
    ├── architecture.md        # data models, scraper design, scheduler, phases
    ├── adding-a-source.md     # how to add another job source
    ├── scraper-architecture.md# how the collection engine fits together
    └── source-permissions.md  # verdicts, attribution, rate limits
```

## Troubleshooting

**`python` is not recognized.**
Python is not on PATH. Reinstall Python and tick "Add Python to PATH", then open a new terminal.

**`(.venv)` does not appear / `activate` fails.**
Run the activate command from the repo root, not from `backend/`:
```bat
cd nepal-it-job-finder
.venv\Scripts\activate
```
In PowerShell the command is `.\.venv\Scripts\Activate.ps1`. If PowerShell blocks it, run `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned` once, then try again. In plain `cmd.exe` the `.bat` form above just works.

**`pip install -r requirements.txt` fails.**
Check the Python version (`python --version` — needs 3.12+). If a package fails to download, check the internet connection and try again. Do not install packages globally; always activate the venv first.

**`npm install` fails.**
Check Node (`node --version` — needs 20+). Delete `frontend/node_modules` and `frontend/package-lock.json` and run `npm install` again only if the install is corrupted — do not delete the lock file otherwise.

**`python manage.py migrate` fails.**
Make sure you are in `backend/` with the venv active, and that `.env` exists at the repo root. If the error mentions `DATABASE_URL`, check the value in `.env` — the default `sqlite:///db.sqlite3` works as-is.

**Port 8000 (or 5173) is already in use.**
Something else is already running on that port. Either stop the other program, or start Django on another port: `python manage.py runserver 8001` — but then the frontend proxy (which points at :8000) will not reach it, so stopping the other program is the better fix. A common cause is a leftover `runserver` window you forgot to close.

**The frontend opens but shows no jobs / "Failed to fetch".**
The backend is not running. Start terminal 1 (`python manage.py runserver` in `backend/`) and reload the page. In development the Vite server proxies `/api` to Django on :8000 — no CORS setup is needed as long as both are running.

**CORS error in the browser console.**
The frontend origin is not allowed. Check `FRONTEND_ORIGIN` in `.env` — it must match the address you open the app at (`http://localhost:5173` by default). Restart `runserver` after changing `.env`.

**"No enabled, collectable sources to run" (scheduler or collect).**
No source is enabled. Open the Sources page and enable Himalayas, or enable it in the Django admin. The scheduler prints the same message when there is nothing to collect yet.

**"Another scheduler is already running (PID …)".**
A scheduler process is already running. That is the lock working as designed — find the other scheduler window and use it, or close it first and start a new one. Never force two schedulers to run at once.

**"database is locked" (SQLite).**
Two processes are writing at the same time. SQLite allows one writer. Close any extra `runserver` or `collect_jobs` you started by accident and keep one backend, one scheduler.

**`createsuperuser` fails.**
The database must exist first — run `python manage.py migrate` before `createsuperuser`. If the username is taken, the error says so; pick another name or log in with the existing one.

**Jobs show up but the count looks wrong / duplicates appear.**
Check the Scraper Logs page for the last run (found/added/duplicates). A second run over the same listings should add 0 and count them as duplicates. If a listing is genuinely duplicated across two sources, it is stored once with the other source linked — report it with the two URLs if you see otherwise.

**The app works, but the scheduler never collects.**
Check three things: the scheduler window is still open (it is a separate process), the source is enabled on the Sources page, and the Source's `collection_interval` (Himalayas: 60 minutes). Use **Sync Now** for an immediate run, and `run_scheduler --once` to test a tick without waiting.

## Development phases (all complete)

1. **Phase 1 — Inspection & planning:** source-permission inventory, architecture plan, scaffold.
2. **Phase 2 — Backend:** Django project, models, admin, SQLite, migrations.
3. **Phase 3 — Scraper engine:** base scraper, normalization, dedup, Himalayas API, fixture-tested.
4. **Phase 4 — API:** DRF endpoints (jobs, sources, bookmarks, applications, dashboard).
5. **Phase 5 — Frontend:** React + Vite dashboard, search, filters, job cards, tracker, sources, logs.
6. **Phase 6 — Automation:** APScheduler, manual sync, expiration management.
7. **Phase 7 — Final testing:** pages, API, persistence, dedup, scheduler restart, Windows run.
8. **Phase 8 — Documentation:** this README, `start.bat`, and the docs in `docs/`.

A phase was not marked complete until its acceptance tests passed (see `docs/architecture.md` §11).

## Rules

- No fake job listings anywhere. No hardcoded jobs in the frontend.
- Never commit the SQLite database (`*.sqlite3`) or secrets (`.env`) — see `.gitignore`.
- Every scraper is independent, one module per source, behind the common interface in `backend/scrapers/`.
- Respect each source's crawl rules, delays, and rate limits. If a source blocks us, stop and log the reason.
- Attribution is a licence condition, not a courtesy — the Job Details page and API responses carry the source credit where the source's terms require it.
