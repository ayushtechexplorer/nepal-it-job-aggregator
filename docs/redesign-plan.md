# Redesign Plan — Nepal IT Job Finder (Premium SaaS UI/UX)

Date: 2026-12-06. Scope: frontend only. Backend untouched; no API
changes. All data stays real — no fake jobs, no fake statistics.

## 1. What exists today (inspected 2026-12-06)

- Stack: React 19, Vite 6, Tailwind CSS v4 (@tailwindcss/vite),
  react-router-dom v7, axios, lucide-react. JavaScript (no TypeScript).
- Pages: Dashboard, Search, Job Details, Saved Jobs, Applications,
  Sources, Scraper Logs. Components: Layout (sidebar + mobile top nav),
  JobCard, StatCard, Pagination. API layer: `src/api/client.js`
  (axios, `/api` proxy to Django :8000). Hooks: `useBookmarks`,
  `useApiError`.
- `index.css` is 12 lines: no design tokens, no dark mode, system font.
- Styling is inconsistent: stone palette with green accents, but badge
  tones use sky/violet/amber; no hover elevation, no skeletons, no
  toasts, no animations, no theme toggle, no global search.
- Dashboard shows 6 stat cards (not clickable) although the statistics
  endpoint returns 8 numbers + last_sync (saved_jobs and
  applications_submitted are fetched but never shown). No charts.
- Search: URL-driven filters work, but no debounce, no filter chips,
  no quick view, no salary filter (API has no salary params).
- Job Details: single column, no sidebar, no copy/share link.
- Sources: cards with Sync Now + toggle; permission shown, but no
  operational status indicator, no history link, no sync-all.
- Logs: plain table + source filter; no search, no status filter,
  no expandable rows, no summary.
- Saved Jobs: list + remove; notes are shown but cannot be edited
  (API has no PATCH on bookmarks — notes are write-only at creation).
- Applications: card list with status select + notes/dates; no Kanban.
- Verify scripts: `frontend/verify-render.cjs` (9 routes) and
  `frontend/verify-interactions.cjs` (search, filter, bookmark, sync
  button) — jsdom-based; extend them for the redesign.

## 2. Design tokens (deep emerald identity)

Tailwind v4, class-based dark mode:
`@custom-variant dark (&:where(.dark, .dark *));` plus semantic
tokens via `@theme inline` backed by CSS variables in `:root` / `.dark`,
so every `bg-surface`, `text-ink`, `border-line` utility adapts.

| Token | Light | Dark |
|---|---|---|
| app background | #f6f7f6 | #0f1113 |
| surface | #ffffff | #17191d |
| surface-2 (muted panel) | #f1f2f1 | #1f2329 |
| ink (text) | #1b1e1c charcoal | #f2f4f3 |
| ink-2 | #4b5563 | #c3c8c6 |
| muted | #6f7470 | #9aa09d |
| line (border) | #e4e6e4 | #2a2e33 |
| accent (text/links) | #047857 emerald-700 | #34d399 emerald-400 |
| accent button | #059669 → hover #047857 | #059669 (white text) |
| accent-soft | #ecfdf5 | #0b2e24 |
| success / warning / danger | #15803d / #b45309 / #b91c1c | #4ade80 / #fbbf24 / #f87171 |

Typography: Inter Variable (@fontsource-variable/inter), system
fallback. Headings tight tracking, body 14–15px, generous spacing.
No gradients, no neon, no glassmorphism, no decorative clutter.
Borders 1px subtle, radius 8–10px, shadows only sm/md on hover.

Motion: CSS keyframes only (fade-slide page enter, skeleton shimmer,
bookmark pop, modal scale-in, toast slide-in, hover lift). Number
count-up via a small rAF hook. `prefers-reduced-motion` disables all
animation. No framer-motion — CSS covers everything needed and keeps
the bundle lean.

## 3. Libraries (added only with a reason)

- **recharts** — charts (jobs over time, by category/location/source/
  experience) with tooltips, legends, responsive layout, animation.
  Hand-rolling SVG charts would be error-prone; Recharts is the
  standard tool for this. Rendered through a `ChartShell` wrapper
  that falls back to fixed-size charts when `ResizeObserver` is
  unavailable (jsdom), so charts still render in verification.
- **@fontsource-variable/inter** — premium typography, bundled
  locally (no webfont CDN dependency).
- NOT added: framer-motion (CSS suffices), react-hot-toast (a ~80-line
  custom Toast provider gives full styling/dark-mode control),
  TanStack Table (tables are simple; custom markup is enough).

## 4. Page-by-page plan

**Layout / Header (all pages):** left sidebar (desktop) with logo +
name, nav, footer note; top header bar with global search (debounced
suggestions from `/jobs/search/`, keyboard navigation, Enter opens
job), theme toggle (persisted in localStorage, honours
prefers-color-scheme on first visit), mobile hamburger → slide-over
nav. No notification bell, no profile menu — no backend for either;
nothing fake.

**Dashboard:** all 8 statistics as clickable cards (Total → search;
New today → newest-first search; Active → search; Internships →
`?job_type=internship`; Fresher → `?experience_level=Fresher`;
Remote → `?work_arrangement=Remote`; Saved → /saved; Applications →
/applications; Last sync → /sources) with animated count-up numbers.
Charts section fed by one client-side aggregation of the jobs list
(`page_size=100`, follow `next` — 188 jobs = 2 requests): jobs
collected per day (7/14/30-day range selector), by category, by
source, by location (top 8), by experience level. Every chart shows
an honest empty state when its data is empty. Recent + closing-soon
job lists stay.

**Search:** debounced (300 ms) keyword input updating the URL;
location + category in the prominent search row; filter sidebar
(category, type, experience, arrangement, location, source, posted
after, deadline before) + sort; active filters as removable chips +
Clear All; result count; pagination. Job cards redesigned (hover
lift + border transition, animated bookmark, badges, quick-view
button opening a modal with description excerpt, skills, salary,
deadline, Apply/Save/Details). Salary filter is NOT added — the API
has no salary query params (see §6, proposed backend change).

**Job Details:** two-column desktop layout. Main: title, company,
badges, description, requirements, skills. Sidebar (sticky): Apply
on Original Website (real `application_url`/`original_job_url`),
Save, Track Application (shows current status + link if already
tracked), source info + attribution, copy link + share (Web Share
API with clipboard fallback) with toast confirmations.

**Sources:** cards with a derived status indicator — Operational
(enabled + collectable + synced, no error), Disabled, Permission
required, Failed (last error), Awaiting configuration (never synced).
Expandable details (method, interval, totals, next sync). Sync Now
per source + Sync All (parallel per-source syncs, honest per-source
spinner/done/failed states). View history links to
`/logs?source=<id>`. Intervals shown read-only (no PATCH endpoint —
see §6).

**Scraper Logs:** summary strip (runs / jobs added / failures, last
7 days, real data). Filters: source, status, text search, date
range — applied client-side over logs fetched with `page_size=100`
(small local dataset). Timeline grouped by day, expandable rows
(error message, duration, counts). No fake live progress anywhere.

**Saved Jobs:** cards + client-side search (title/company) and
category filter over fetched bookmarks; remove bookmark. Notes stay
read-only (no PATCH endpoint — see §6).

**Applications:** Kanban board (6 status columns, HTML5 drag-and-drop
→ PATCH status, per-card status select as accessible fallback) with
a List view toggle (the existing card layout). Counts per column.
Database stays the source of truth.

**Micro-interactions:** page fade-slide on route change, hover
lifts, bookmark pop, modal/dropdown animations, skeleton loading for
lists and stats, toasts for save/track/copy/sync outcomes, tooltips
via `title` attributes, expandable sections. All subtle and fast.

**Dark mode:** full coverage via the token system (every page,
cards, filters, tables, modals, dropdowns, charts — chart colours
come from a theme-aware hook). Persisted locally.

**Responsive:** desktop-first; sidebar → top bar + drawer on
mobile; filter sidebar becomes a collapsible panel; Kanban scrolls
horizontally; charts resize; no horizontal overflow.

## 5. Component structure (no massive files)

- `src/context/ThemeContext.jsx` — theme state + toggle + persistence.
- `src/context/ToastContext.jsx` — toast provider + `useToast()`.
- `src/components/ui.jsx` — Badge, Skeleton, EmptyState, ErrorBanner,
  Spinner, Modal, Chip, SectionTitle.
- `src/components/Layout.jsx` — sidebar + header + global search +
  mobile drawer (rewritten).
- `src/components/JobCard.jsx` — redesigned card + `badgeTone`.
- `src/components/QuickView.jsx` — job quick-view modal.
- `src/components/StatCard.jsx` — clickable, animated numbers.
- `src/components/charts.jsx` — ChartShell + the five dashboard
  charts + aggregation helpers.
- `src/components/Kanban.jsx` — applications board.
- `src/hooks.js` — add `useDebounce`, `useAnimatedNumber`,
  `useAllJobs`, `useAllLogs` (paginated fetch-all helpers).
- `src/api/client.js` — add `fetchAllJobs(params)`,
  `fetchAllLogs(params)` (follow `next` links).
- Pages rewritten in place; routes unchanged.

## 6. Proposed backend changes (NOT implemented — frontend only)

1. **Salary range filter:** add `salary_min` / `salary_max` query
   params to the jobs list (e.g. `?salary_min=50000`) so the Search
   page can offer a real salary filter. Currently no such params
   exist, so no salary filter was added.
2. **Source interval configuration:** allow PATCH on
   `/api/sources/{id}/` (at least `collection_interval`) so the
   Sources page can offer interval editing. Currently sources are
   read-only except toggle/sync.
3. **Bookmark notes editing:** allow PATCH on
   `/api/bookmarks/{id}/` (`notes`) so Saved Jobs can edit notes.
   Currently notes are write-only at creation.

## 7. Verification

- Full backend suite must still pass (237 tests) — backend untouched.
- `npm run build` must pass (new deps: recharts, Inter).
- Extend `verify-render.cjs` (new expectations: 8 stats, charts
  section, theme toggle, kanban/list) and `verify-interactions.cjs`
  (filter chips + Clear All, quick view modal, theme toggle persists,
  kanban status change via select, copy-link toast) and run both
  against the real backend + real data. Real-browser check is not
  possible in this VM (jsdom only) — note that in the final report.
- Commit on main when green.
