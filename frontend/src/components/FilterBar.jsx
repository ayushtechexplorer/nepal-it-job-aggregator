/** Inline filter bar: the search filters shown directly beneath the
    search input (no hidden sidebar). Shared by the Search page (where
    it controls the listing) and the Dashboard (where it feeds the
    search navigation). Only Category and Location are shown — the
    Source dropdown was removed 2026-12-07 at the user's request:
    source names and scraper logs are admin-only now (Django admin),
    never shown in this app. The "Nepali companies only" toggle
    stays: it filters by source internally in the pages (Search.jsx /
    Dashboard.jsx derive the Nepali list from GET /api/sources/ and
    GET /api/meta/) without naming any source here. The date filters
    and the Job type / Experience / Arrangement dropdowns were removed
    at the user's request (the backend still supports them; URL params
    for them still work).

    NOTHING is hardcoded here: categories and locations come from
    GET /api/meta/ (passed in as `meta`). When a category or location
    is added, update the backend only — this file needs no change.
    While `meta` is still loading the dropdowns show just their
    "All …" option; the pages fetch meta on mount. */

export default function FilterBar({
  filters,
  onChange,
  nepali,
  onToggleNepali,
  meta,
}) {
  const categories = meta?.categories || [];
  const locations = meta?.locations || [];

  const selectCls =
    "w-full rounded-lg border border-line bg-surface px-2 py-2 text-sm text-ink outline-none transition-colors focus:border-accent focus:ring-2 focus:ring-accent/20";
  const labelCls = "mb-1 block text-xs font-medium text-muted";

  return (
    <div className="rounded-xl border border-line bg-surface p-3 shadow-sm">
      <div className="flex flex-wrap items-end gap-3">
        <button
          type="button"
          role="switch"
          aria-checked={nepali}
          aria-label="Nepali companies only"
          onClick={() => onToggleNepali(!nepali)}
          title={
            nepali
              ? "Showing jobs from Nepali portals only — click to show all sources"
              : "Showing jobs from all sources — click for Nepali portals only"
          }
          className="flex items-center gap-2.5 rounded-lg border border-line bg-surface-2 px-3 py-2 transition-colors hover:border-accent"
        >
          <span
            aria-hidden="true"
            className={`relative h-6 w-11 shrink-0 rounded-full transition-colors ${
              nepali ? "bg-accent" : "bg-line"
            }`}
          >
            <span
              className={`absolute top-0.5 h-5 w-5 rounded-full bg-white shadow transition-all ${
                nepali ? "left-[22px]" : "left-0.5"
              }`}
            />
          </span>
          <span className="text-left">
            <span className="block text-sm font-semibold text-ink">
              Nepali companies only
            </span>
            <span className="block text-xs text-muted">
              {nepali
                ? "Jobs from Nepali portals"
                : "Jobs from all sources"}
            </span>
          </span>
        </button>

        <label className="block min-w-[170px] flex-1">
          <span className={labelCls}>Category</span>
          <select
            value={filters.category}
            onChange={(e) => onChange({ category: e.target.value })}
            className={selectCls}
            aria-label="Category"
          >
            <option value="">All categories</option>
            {categories.map((c) => (
              <option key={c} value={c}>
                {c}
              </option>
            ))}
          </select>
        </label>

        <label className="block min-w-[150px] flex-1">
          <span className={labelCls}>Location</span>
          <select
            value={filters.location}
            onChange={(e) => onChange({ location: e.target.value })}
            className={selectCls}
            aria-label="Location"
          >
            <option value="">Any location</option>
            {locations.map((l) => (
              <option key={l} value={l}>
                {l}
              </option>
            ))}
          </select>
        </label>
      </div>
    </div>
  );
}
