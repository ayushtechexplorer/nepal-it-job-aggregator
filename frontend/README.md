# frontend/ — React + Vite + Tailwind app (Phase 5)

## Run it (development)

```bash
# Terminal 1 — backend (from the project root)
python -m venv .venv
.venv\Scripts\activate          # Windows; on Linux/macOS: source .venv/bin/activate
pip install -r requirements.txt
cd backend
python manage.py migrate
python manage.py runserver      # Django API on http://127.0.0.1:8000

# Terminal 2 — frontend (from the project root)
cd frontend
npm install
npm run dev                     # Vite dev server on http://localhost:5173
```

The Vite dev server proxies `/api` to Django on :8000, so no CORS setup is
needed in development. To point a built app at a different backend, set
`VITE_API_URL` (e.g. in a `.env` file) to the backend base URL.

```bash
npm run build   # production build into frontend/dist/
npm run preview # serve the production build locally
```

## Verification

```bash
# With the backend running and `npm run preview` up:
npm run verify  # jsdom render + interaction checks for every page
```

The checks render every page against the real API data and exercise
search, filters, bookmarking, and the Sources sync button. (The
Playwright script `verify_frontend.py` is kept for Windows, where a real
Chromium can be installed — this VM cell blocks Chromium downloads, so
`npm run verify` is the check that runs here.)

## Structure

```
frontend/
    package.json         # react, vite, tailwindcss, axios, lucide-react
    vite.config.js       # dev-server proxy to the Django API on :8000
    index.html
    src/
        main.jsx
        App.jsx          # routes
        api/client.js    # Axios client for /api/* + date/skill helpers
        hooks.js         # shared bookmark state, error handling
        pages/           # Dashboard, Search, JobDetails, SavedJobs,
                         #   Applications, Sources, ScraperLogs
        components/      # Layout, JobCard, StatCard, Pagination
        index.css        # Tailwind; white/light-grey, dark text, green accent
```

## Design

Minimalist: white/light-grey surfaces, dark text, green primary accent, no
gradients, no excessive animation. Responsive (sidebar nav on desktop,
top nav on mobile).

## Rules

- No hardcoded job listings — every job comes from the backend API.
- No fake data in production. The database holds only collected listings.
- A Prohibited source can never be enabled or synced from the UI; the
  backend refuses it too.
