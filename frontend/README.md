# frontend/ — the live page, served by Django

## What is live

The live site is the single file **`index.html`** — one page of vanilla
JavaScript that talks to the Django API on the same port. Edit this file
for any UI change. There is no build step and no Node.js involved.

## How it is served

Django serves this page at `/` and its photos at `/images/...`
(see `backend/config/urls.py`). Once the backend is running, open the app
at http://127.0.0.1:8000. There is no separate frontend server.

## Structure

```
frontend/
    index.html           # the live page — this is the site
    public/images/       # local photos used by the live page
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
