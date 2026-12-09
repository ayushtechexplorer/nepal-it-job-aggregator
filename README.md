# Nepal IT Job Finder

One website that collects IT jobs and internships from many Nepali and remote job sites into a single dashboard — so you don't have to visit every site every day.

Runs on your own computer. No public hosting. No fake listings: every job shown comes from the local database, collected from a source that allows automated collection.

**Status: all 8 phases complete.** 368 backend tests passing. About 340 real jobs collected from 13 sources. See [docs/architecture.md](docs/architecture.md) for the design.

## Quick start

Already set up once? Just double-click **`start.bat`** in the project folder. It opens three windows — backend, frontend, scheduler — and the app opens at http://localhost:5173.

To stop everything, close the three windows (or press Ctrl+C in each).

Want a link you can open on your phone or share? After `start.bat`, double-click **`run-tunnel.bat`**. It prints a public link and opens it in your browser. The link changes every time you run it, and it dies when you close the tunnel window.

## What you need first

Install these once, before anything else:

- **Python 3.12 or newer** — https://www.python.org/downloads/ (tick **"Add Python to PATH"** during install). Check it worked: `python --version`
- **Node.js 20 or newer (LTS)** — https://nodejs.org/ (the LTS download includes npm). Check it worked: `node --version` and `npm --version`
- **Git, any recent version** — https://git-scm.com/downloads. Check it worked: `git --version`

If `python` is not found after installing, close the terminal and open a new one, or tick the PATH box and reinstall. On Windows, `python` and `py` both work; this guide uses `python`.

## First-time setup (5 steps)

### 1. Get the project folder

```bat
git clone https://github.com/ayushtechexplorer/nepal-it-job-aggregator.git
cd nepal-it-job-finder
```

Replace `<you>` with your GitHub username. Note: the project is not on GitHub yet, so if you are setting it up on this same PC, you already have the folder — skip to step 2.

### 2. Backend — set up Python and install what it needs

From the project folder:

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

Then make a secret key:

```bat
python -c "from django.core.management.utils import get_random_secret_key; print(get_random_secret_key())"
```

Copy the printed key into `DJANGO_SECRET_KEY` in `.env`. Never share `.env` or put it on GitHub — it is in `.gitignore` for a reason.

The defaults in `.env.example` already work on your own computer: SQLite database, timezone `Asia/Kathmandu`, frontend at `http://localhost:5173`.

### 4. Backend — create the database and an admin account

Still in the project folder, with the virtual environment active:

```bat
cd backend
python manage.py migrate
python manage.py createsuperuser
```

`migrate` creates the database file (`backend/db.sqlite3`) and all its tables. `createsuperuser` asks for a username, email, and password — this is your Django admin login. The database file is yours alone; never put it on GitHub.

### 5. Frontend — install its packages

From the project folder, in a **second** terminal:

```bat
cd frontend
npm install
```

This downloads what the frontend needs into `frontend/node_modules/` (ignored by Git, never committed).

## Running the app

Keep three terminals open while you use the app. Or run `start.bat` instead — it does the same thing.

- **Terminal 1 — Backend** (Django API + admin): `cd backend`, then `python manage.py runserver` → http://127.0.0.1:8000
- **Terminal 2 — Frontend** (Vite dev server, serves the site): `cd frontend`, then `npm run dev` → http://localhost:5173
- **Terminal 3 — Scheduler** (automatic collection): `cd backend`, then `python manage.py run_scheduler` → no web page

Good to know:

- Turn on the virtual environment (`.venv\Scripts\activate`) in terminals 1 and 3 before the Python commands. Terminal 2 needs only Node/npm.
- Open the app at **http://localhost:5173**. The admin panel is at **http://127.0.0.1:8000/admin/** (log in with the account from step 4).
- The scheduler is a **separate process** — it never starts with `runserver`. Starting a second one refuses with "Another scheduler is already running". That is on purpose: two schedulers would collect the same jobs twice.
- Each source is collected about once an hour. Changing a source in the admin panel takes effect without restarting anything.

## Getting jobs in (first collection)

On a fresh database there are no jobs yet. Collect some from the command line (virtual environment active, from the project folder):

```bat
cd backend
python manage.py collect_jobs --source himalayas --max-jobs 20 --max-pages 1
```

Handy variations:

```bat
python manage.py collect_jobs --source himalayas --dry-run     :: checks the parsing, writes nothing
python manage.py run_scheduler --once                          :: one collection round for every enabled source, then exits
python manage.py run_scheduler --once --source himalayas       :: one round for one source only
```

After that, the scheduler keeps collecting on its own every hour.

## How to use the app

- **Home** — total jobs, new today, internships, fresher and remote counts, last sync time, and the jobs closing soon.
- **Search** — search by title, company, or skills, with filters for category, job type, location, work type, and source. Several filters work at once.
- **Job details** — full description (with headings and bullet points like the original listing), skills, salary when the source states it, deadline, and where it came from. **Apply on Original Website** opens the source's own listing — you always apply on the original site, never here.
- **Saved Jobs** — bookmark jobs to look at later.

Sources, collection logs, and job expiry are managed in the Django admin panel (http://127.0.0.1:8000/admin/), not in the app itself.

## Where the jobs come from

The most important rule of this project: only collect from sites that allow it.

- **Official APIs first, then official RSS feeds, then public pages where automated access is allowed.**
- Never get around logins, CAPTCHAs, anti-bot measures, rate limits, or access restrictions.
- If a source forbids automated collection, it is marked **Prohibited** and its collector stays off — no exceptions, even if the listings are publicly visible.
- If a source cannot be checked, it is marked **Unknown** until it is checked.
- Never invent an API address or feed. Every collection method was checked live.

**13 sources collect:** Merojob, Kumari Job, JobAxle, Mero Rojgari, SathiJob, JobsNepal, InternSathi, Himalayas, We Work Remotely, Remote OK, Jobicy, Remotive, Working Nomads. LinkedIn, Indeed, Glassdoor, Wellfound, and Internshala do not allow it, so they are left out. See [docs/source-inventory.md](docs/source-inventory.md) for every verdict.

## What's inside

```
nepal-it-job-finder/
├── README.md                  # this file
├── requirements.txt           # backend packages (pinned versions)
├── .env.example               # copy to .env and fill in
├── start.bat                  # Windows launcher: backend + frontend + scheduler
├── run-tunnel.bat             # public link for the site (Cloudflare tunnel)
├── backend/
│   ├── manage.py
│   ├── config/                # settings.py, urls.py, wsgi.py, asgi.py
│   ├── jobs/                  # Job, Source, SavedJob, Application, ScraperLog
│   │                          # models + admin + tests + collect_jobs command
│   ├── api/                   # API endpoints: jobs, sources, bookmarks,
│   │                          # applications, dashboard numbers
│   ├── scrapers/              # collection engine: base scraper, normalizer,
│   │                          # deduplicator, registry, one file per source
│   ├── scheduler/             # automatic collection + run_scheduler command
│   └── db.sqlite3             # local database — never committed
├── frontend/
│   ├── index.html             # the live page — edit this for any UI change
│   ├── package.json           # vite setup
│   ├── vite.config.js         # dev server on :5173, /api goes to :8000
│   └── src/                   # old React code — not used by the live page
└── docs/
    ├── source-inventory.md    # permission verdicts for all investigated sources
    ├── architecture.md        # data models, scraper design, scheduler, phases
    ├── adding-a-source.md     # how to add another job source
    ├── scraper-architecture.md# how the collection engine fits together
    └── source-permissions.md  # verdicts, attribution, rate limits
```

Note: the live frontend is the single file `frontend/index.html`. The old React code in `frontend/src/` is not loaded by the site — don't edit it.

Built in 8 phases, all complete: backend, scraper engine, API, frontend, automation, testing, documentation. A phase was only marked complete when its tests passed (see `docs/architecture.md`).

## If something goes wrong

**`python` is not recognized.**
Python is not on PATH. Reinstall Python and tick "Add Python to PATH", then open a new terminal.

**`(.venv)` does not appear / `activate` fails.**
Run the activate command from the project folder, not from `backend/`:
```bat
.venv\Scripts\activate
```
In PowerShell the command is `.\.venv\Scripts\Activate.ps1`. If PowerShell blocks it, run `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned` once, then try again. In plain `cmd.exe` the `.bat` form above just works.

**`pip install -r requirements.txt` fails.**
Check the Python version (`python --version` — needs 3.12+). If a package fails to download, check the internet and try again. Always turn on the venv first; never install packages globally.

**`npm install` fails.**
Check Node (`node --version` — needs 20+). Delete `frontend/node_modules` and run `npm install` again only if the install is corrupted.

**`python manage.py migrate` fails.**
Make sure you are in `backend/` with the venv active, and that `.env` exists in the project folder. If the error mentions `DATABASE_URL`, check the value in `.env` — the default works as-is.

**Port 8000 (or 5173) is already in use.**
Something else is already running on that port — usually a leftover server window you forgot to close. Close it and try again. Starting Django on another port will not help, because the frontend looks for it on :8000.

**The page opens but shows no jobs / "Failed to fetch".**
The backend is not running. Start terminal 1 (`python manage.py runserver` in `backend/`) and reload the page.

**"Another scheduler is already running (PID …)".**
A scheduler is already running — that message means the lock is working. Find the other scheduler window and use it, or close it first. Never run two schedulers at once.

**"database is locked" (SQLite).**
Two processes are writing at the same time. Close any extra `runserver` or `collect_jobs` you started by accident and keep one backend, one scheduler.

**`createsuperuser` fails.**
Run `python manage.py migrate` first — the database must exist. If the username is taken, pick another name or log in with the existing one.

**The app works, but the scheduler never collects.**
Check three things: the scheduler window is still open (it is a separate process), the source is enabled in the admin panel, and enough time has passed (about an hour per source). Use `run_scheduler --once` to test a round without waiting.

## Rules

- No fake job listings anywhere. No hardcoded jobs in the frontend.
- Never put the database (`*.sqlite3`) or secrets (`.env`) on GitHub — see `.gitignore`.
- Every source has its own collector file, behind the common interface in `backend/scrapers/`.
- Respect each source's rules, delays, and rate limits. If a source blocks us, stop and record why.
- Credit the source where its terms require it — the job details page and API answers carry the source credit.
