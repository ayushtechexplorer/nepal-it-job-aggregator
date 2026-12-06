# frontend/ — React + Vite + Tailwind app (built in Phase 5)

Planned layout (do not create code until Phase 5):

```
frontend/
    package.json         # react, vite, tailwindcss, axios, lucide-react
    vite.config.js       # dev-server proxy to the Django API on :8000
    index.html
    src/
        main.jsx
        App.jsx
        api/             # Axios client for /api/*
        pages/           # Dashboard, Search, JobDetails, SavedJobs, Applications,
                         #   Sources, ScraperLogs
        components/      # JobCard, SearchBar, FilterPanel, StatCard, ...
        styles/          # Tailwind setup; white/light-grey surfaces, green accent
```

Design: minimalist, white and light-grey surfaces, dark text, green primary accent, no gradients, no excessive animation. Responsive.

Rules: no hardcoded job listings — every job comes from the backend API. No fake data in production.
