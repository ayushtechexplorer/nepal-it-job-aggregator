# Nepal IT Job Finder

One website that brings all IT jobs and internships in Nepal into a single place.

## The problem

Right now, a job seeker has to open 13 different sites one by one, every day, to find IT jobs. That's slow, and good jobs get missed.

## What this does

Nepal IT Job Finder checks all 13 sites every hour and puts every IT job on one page.

- **Finds new IT jobs from 13 sites** — Nepali sites like Merojob and Kumari Job, plus worldwide remote sites like Himalayas, Remote OK and We Work Remotely
- **Throws out non-IT jobs** like sales and marketing, so the list stays clean
- **Sorts jobs into categories** like Web Development, Mobile Development, AI & Data, QA, DevOps & Cloud, Cybersecurity, and UI/UX & Graphic Design
- **Shows jobs as cards** you can search, filter, and save with a heart
- **Marks old jobs as expired**, and every card links back to the original site — you always apply on the original site, never here

360+ real jobs collected so far. 368 tests passing. No fake listings anywhere: every job comes from a source that allows automated collection.

## Tech stack

- **Backend:** Python, Django, Django REST Framework, SQLite, APScheduler
- **Frontend:** a single page in `templates/index.html` (vanilla JavaScript), served by Django on the same port — photos in `static/images/`, no separate frontend server, no build step
- **Collection:** one scraper file per source, behind a shared interface, with deduplication and expiry built in

## Run it yourself

There is no public demo — it runs on your own computer. Setup takes about 10 minutes. You only need Python and Git.

### What you need first

- **Python 3.12 or newer** — https://www.python.org/downloads/ (tick **"Add Python to PATH"** during install). Check it worked: `python --version`
- **Git, any recent version** — https://git-scm.com/downloads. Check it worked: `git --version`

### 1. Get the project

```bat
git clone https://github.com/ayushtechexplorer/nepal-it-job-aggregator.git
cd nepal-it-job-aggregator
```

### 2. Set up Python and install what it needs

From the project folder:

```bat
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
```

You should see `(.venv)` at the start of the prompt.

### 3. Set your secrets

```bat
copy .env.example .env
```

Then make a secret key:

```bat
python -c "from django.core.management.utils import get_random_secret_key; print(get_random_secret_key())"
```

Copy the printed key into `DJANGO_SECRET_KEY` in `.env`. Never share `.env` or put it on GitHub — it is in `.gitignore` for a reason.

The defaults in `.env.example` already work on your own computer: SQLite database, timezone `Asia/Kathmandu`.

### 4. Create the database and an admin account

Still in the project folder, with the virtual environment active:

```bat
python manage.py migrate
python manage.py createsuperuser
```

`migrate` creates the database file (`db.sqlite3`) and all its tables. `createsuperuser` asks for a username, email, and password — this is your Django admin login. The database file is yours alone; never put it on GitHub.

### Start everything

The easy way: double-click **`start.bat`** in the project folder. It opens two windows — server and scheduler — and the site opens at http://127.0.0.1:8000. To stop everything, close the two windows (or press Ctrl+C in each).

Or start each part by hand:

- **Server** (Django — site, API, and admin): `python manage.py runserver` → http://127.0.0.1:8000
- **Scheduler** (automatic collection): `python manage.py run_scheduler` → no web page

Turn on the virtual environment (`.venv\Scripts\activate`) in both terminals before the Python commands.

Want a link you can open on your phone or share? After `start.bat`, double-click **`run-tunnel.bat`**. It prints a public link and opens it in your browser. The link changes every time you run it, and it dies when you close the tunnel window.

## Getting jobs in (first collection)

On a fresh database there are no jobs yet. Collect some from the command line (virtual environment active, from the project folder):

```bat
python manage.py collect_jobs --source himalayas --max-jobs 20 --max-pages 1
```

Handy variations:

```bat
python manage.py collect_jobs --source himalayas --dry-run     :: checks the parsing, writes nothing
python manage.py run_scheduler --once                          :: one collection round for every enabled source, then exits
python manage.py run_scheduler --once --source himalayas       :: one round for one source only
```

After that, the scheduler keeps collecting on its own, about once an hour per source.

## How to use the app

- **Home** — total jobs, new today, internships, fresher and remote counts, last sync time, and the jobs closing soon.
- **Search** — search by title, company, or skills, with filters for category, job type, location, work type, and source. Several filters work at once.
- **Job details** — full description (with headings and bullet points like the original listing), skills, salary when the source states it, deadline, and where it came from. **Apply on Original Website** opens the source's own listing.
- **Saved Jobs** — bookmark jobs to look at later.

Sources, collection logs, and job expiry are managed in the Django admin panel (http://127.0.0.1:8000/admin/), not in the app itself.

## Where the jobs come from

The most important rule of this project: only collect from sites that allow it.

- **Official APIs first, then official RSS feeds, then public pages where automated access is allowed.**
- Never get around logins, CAPTCHAs, anti-bot measures, rate limits, or access restrictions.
- If a source forbids automated collection, it is marked **Prohibited** and its collector stays off — no exceptions, even if the listings are publicly visible.
- If a source cannot be checked, it is marked **Unknown** until it is checked.
- Never invent an API address or feed. Every collection method was checked live.

**13 sources collect:** Merojob, Kumari Job, JobAxle, Mero Rojgari, SathiJob, JobsNepal, InternSathi, Himalayas, We Work Remotely, Remote OK, Jobicy, Remotive, Working Nomads. LinkedIn, Indeed, Glassdoor, Wellfound, and Internshala do not allow it, so they are left out.

## How collection works

1. The scheduler runs each source's collector about once an hour.
2. Each collector fetches new listings and drops anything that is not an IT job.
3. Jobs are sorted into categories by their title and description (for example, Python + Django → Web, Python + TensorFlow → AI & Data, Python + Selenium → QA).
4. Duplicates are skipped; a listing seen again just updates its last-seen time.
5. Expired jobs are marked expired, not deleted. A listing missed in 3 straight checks becomes inactive. Saved jobs are never touched.

## What's inside

```
nepal-it-job-aggregator/
├── manage.py                  # Django entry point — run commands from here
├── README.md                  # this file
├── requirements.txt           # Python packages (pinned versions)
├── .env.example               # copy to .env and fill in
├── start.bat                  # Windows launcher: server + scheduler
├── run-tunnel.bat             # public link for the site (Cloudflare tunnel)
├── config/                    # settings.py, urls.py, views.py, wsgi.py, asgi.py
├── jobs/                      # Job, Source, SavedJob, Application, ScraperLog
│                              # models + admin + tests + collect_jobs command
├── api/                       # API endpoints: jobs, sources, bookmarks,
│                              # applications, dashboard numbers
├── scrapers/                  # collection engine: base scraper, normalizer,
│                              # deduplicator, registry, one file per source
├── scheduler/                 # automatic collection + run_scheduler command
├── templates/
│   └── index.html             # the live page — edit this for any UI change
├── static/
│   └── images/                # local photos used by the live page
└── db.sqlite3                 # local database — never committed
```

## If something goes wrong

**`python` is not recognized.**
Python is not on PATH. Reinstall Python and tick "Add Python to PATH", then open a new terminal.

**`(.venv)` does not appear / `activate` fails.**
Run the activate command from the project folder:
```bat
.venv\Scripts\activate
```
In PowerShell the command is `.\.venv\Scripts\Activate.ps1`. If PowerShell blocks it, run `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned` once, then try again. In plain `cmd.exe` the `.bat` form above just works.

**`pip install -r requirements.txt` fails.**
Check the Python version (`python --version` — needs 3.12+). If a package fails to download, check the internet and try again. Always turn on the venv first; never install packages globally.

**`python manage.py migrate` fails.**
Make sure you are in the project folder with the venv active, and that `.env` exists there. If the error mentions `DATABASE_URL`, check the value in `.env` — the default works as-is.

**Port 8000 is already in use.**
Something else is already running on that port — usually a leftover server window you forgot to close. Close it and try again.

**The page opens but shows no jobs / "Failed to fetch".**
The server is not running. Start it (`python manage.py runserver` in the project folder) and reload the page.

**"Another scheduler is already running (PID …)".**
A scheduler is already running — that message means the lock is working. Find the other scheduler window and use it, or close it first. Never run two schedulers at once.

**"database is locked" (SQLite).**
Two processes are writing at the same time. Close any extra `runserver` or `collect_jobs` you started by accident and keep one server, one scheduler.

**The app works, but the scheduler never collects.**
Check three things: the scheduler window is still open (it is a separate process), the source is enabled in the admin panel, and enough time has passed (about an hour per source). Use `run_scheduler --once` to test a round without waiting.

## Rules

- No fake job listings anywhere. No hardcoded jobs in the frontend.
- Never put the database (`*.sqlite3`) or secrets (`.env`) on GitHub — see `.gitignore`.
- Every source has its own collector file, behind the common interface in `scrapers/`.
- Respect each source's rules, delays, and rate limits. If a source blocks us, stop and record why.
- Credit the source where its terms require it — the job details page and API answers carry the source credit.
