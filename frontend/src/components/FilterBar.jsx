/** Inline filter bar: the search filters shown directly beneath the
    search input (no hidden sidebar). Shared by the Search page (where
    it controls the listing) and the Dashboard (where it feeds the
    search navigation). Only Category, Location and Source are shown —
    the date filters and the Job type / Experience / Arrangement
    dropdowns were removed at the user's request (the backend still
    supports them; URL params for them still work). */

export const NEPALI_SOURCES = ["JobsNepal", "InternSathi", "F3 Jobs"];

export const CATEGORIES = [
  "Web Development",
  "Software Development",
  "Python and Backend",
  "AI and Data",
  "Other IT Roles",
];

export const LOCATIONS = [
  "Kathmandu",
  "Lalitpur",
  "Bhaktapur",
  "Pokhara",
  "Butwal",
  "Biratnagar",
  "Chitwan",
  "Dharan",
  "Remote",
];

const selectCls =
  "w-full rounded-lg border border-line bg-surface px-2 py-2 text-sm text-ink outline-none transition-colors focus:border-accent focus:ring-2 focus:ring-accent/20";
const labelCls = "mb-1 block text-xs font-medium text-muted";

export default function FilterBar({
  filters,
  onChange,
  nepali,
  onToggleNepali,
  sources,
}) {
  const allSources = sources || [];
  const nepaliSources = allSources.filter((s) =>
    NEPALI_SOURCES.includes(s.source_name),
  );
  const sourceOptions = nepali ? nepaliSources : allSources;
  // If the toggle is on but the selected source is not Nepali, the
  // dropdown shows the "All Nepali sources" placeholder instead of a
  // stale foreign value (the page clears it when the toggle flips on).
  const sourceValue = nepali
    ? NEPALI_SOURCES.includes(filters.source)
      ? filters.source
      : ""
    : filters.source;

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
            {CATEGORIES.map((c) => (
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
            {LOCATIONS.map((l) => (
              <option key={l} value={l}>
                {l}
              </option>
            ))}
          </select>
        </label>

        <label className="block min-w-[170px] flex-1">
          <span className={labelCls}>Source</span>
          <select
            value={sourceValue}
            onChange={(e) => onChange({ source: e.target.value })}
            className={selectCls}
            aria-label="Source"
          >
            <option value="">
              {nepali ? "All Nepali sources" : "All sources"}
            </option>
            {sourceOptions.map((s) => (
              <option key={s.id} value={s.source_name}>
                {s.source_name}
              </option>
            ))}
          </select>
        </label>
      </div>
    </div>
  );
}
