# frontend/ — the live page, served by Vite

## What is live

The live site is the single file **`index.html`** — one page of vanilla
JavaScript that talks to the Django API. Edit this file for any UI change.

`src/` is the old React app, kept for reference. It is **not** loaded by the
live page — don't edit it expecting a change on the site.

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
needed in development. Open the app at http://localhost:5173.

`npm run build`, `npm run preview` and `npm run verify` are scripts from
the old React app setup (`verify` runs jsdom render + interaction checks
on the React pages).

## Structure

```
frontend/
    index.html           # the live page — this is the site
    package.json         # vite setup
    vite.config.js       # dev-server proxy to the Django API on :8000
    public/images/       # local photos used by the live page
    src/                 # old React code — not used by the live page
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
