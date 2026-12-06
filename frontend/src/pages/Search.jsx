import { Search as SearchIcon, SlidersHorizontal, X } from "lucide-react";
import { useCallback, useEffect, useMemo, useState } from "react";
import { useSearchParams } from "react-router-dom";
import { api } from "../api/client";
import JobCard from "../components/JobCard";
import Pagination from "../components/Pagination";
import QuickView from "../components/QuickView";
import { Chip, EmptyState, ErrorBanner, Skeleton } from "../components/ui";
import { useToast } from "../context/ToastContext";
import { useApiError, useBookmarks, useDebounce } from "../hooks";

const CATEGORIES = ["Web Development", "Software Development", "Python and Backend", "AI and Data", "Other IT Roles"];
const JOB_TYPES = [
  { value: "full-time", label: "Full-time" },
  { value: "part-time", label: "Part-time" },
  { value: "internship", label: "Internship" },
  { value: "contract", label: "Contract" },
  { value: "not specified", label: "Not specified" },
];
const EXPERIENCE = ["Internship", "Fresher", "Entry-level", "Junior", "Mid-level", "Senior", "Experienced", "Not specified"];
const ARRANGEMENTS = ["On-site", "Hybrid", "Remote", "Not specified"];
const SORTS = [
  { value: "newest", label: "Newest first" },
  { value: "oldest", label: "Oldest first" },
  { value: "deadline", label: "Deadline approaching" },
  { value: "relevant", label: "Most relevant" },
];

const EMPTY_FILTERS = {
  category: "",
  job_type: "",
  experience_level: "",
  work_arrangement: "",
  location: "",
  source: "",
  posted_after: "",
  deadline_before: "",
  sort: "newest",
};

const FILTER_LABELS = {
  category: "Category",
  job_type: "Type",
  experience_level: "Experience",
  work_arrangement: "Arrangement",
  location: "Location",
  source: "Source",
  posted_after: "Posted after",
  deadline_before: "Deadline before",
};

function readParams(searchParams) {
  const f = { ...EMPTY_FILTERS };
  Object.keys(EMPTY_FILTERS).forEach((key) => {
    const v = searchParams.get(key);
    if (v) f[key] = v;
  });
  return { q: searchParams.get("q") || "", filters: f, page: Number(searchParams.get("page") || 1) };
}

export default function Search() {
  const [searchParams, setSearchParams] = useSearchParams();
  const { q, filters, page } = useMemo(() => readParams(searchParams), [searchParams]);
  const [queryInput, setQueryInput] = useState(q);
  const debouncedQuery = useDebounce(queryInput, 300);
  const [jobs, setJobs] = useState([]);
  const [count, setCount] = useState(0);
  const [loading, setLoading] = useState(false);
  const [sources, setSources] = useState([]);
  const [filtersOpen, setFiltersOpen] = useState(false);
  const [quickView, setQuickView] = useState(null);
  const { error, showError, setError } = useApiError();
  const { savedMap, toggleSave } = useBookmarks();
  const { toast } = useToast();

  useEffect(() => {
    setQueryInput(q);
  }, [q]);

  // Debounced search: typing updates the URL (and the results) after a pause.
  useEffect(() => {
    if (debouncedQuery === q) return;
    const next = new URLSearchParams(searchParams);
    if (debouncedQuery.trim()) next.set("q", debouncedQuery.trim());
    else next.delete("q");
    next.delete("page");
    setSearchParams(next);
  }, [debouncedQuery, q, searchParams, setSearchParams]);

  useEffect(() => {
    api.getSources().then((data) => setSources(data.results || [])).catch(() => {});
  }, []);

  const fetchJobs = useCallback(async () => {
    setLoading(true);
    setError("");
    const params = { page, sort: filters.sort };
    Object.entries(filters).forEach(([key, value]) => {
      if (key !== "sort" && value) params[key] = value;
    });
    try {
      const data = q.trim()
        ? await api.searchJobs(q.trim(), params)
        : await api.listJobs(params);
      setJobs(data.results || []);
      setCount(data.count || 0);
    } catch (err) {
      showError(err);
      setJobs([]);
      setCount(0);
    } finally {
      setLoading(false);
    }
  }, [q, filters, page, setError, showError]);

  useEffect(() => {
    fetchJobs();
  }, [fetchJobs]);

  const updateParams = (patch, resetPage = true) => {
    const next = new URLSearchParams(searchParams);
    Object.entries(patch).forEach(([key, value]) => {
      if (value) next.set(key, value);
      else next.delete(key);
    });
    if (resetPage) next.delete("page");
    setSearchParams(next);
  };

  const handleToggleSave = async (job) => {
    const wasSaved = savedMap.has(job.id);
    try {
      await toggleSave(job);
      toast(wasSaved ? "Removed from saved jobs." : "Saved. Find it under Saved Jobs.", "success");
    } catch {
      toast("Could not save that job. Try again.", "error");
    }
  };

  const activeChips = [];
  if (q) activeChips.push({ key: "q", label: `“${q}”` });
  Object.entries(filters).forEach(([key, value]) => {
    if (!value || (key === "sort" && value === "newest")) return;
    const label =
      key === "job_type"
        ? JOB_TYPES.find((t) => t.value === value)?.label || value
        : value;
    activeChips.push({ key, label: `${FILTER_LABELS[key]}: ${label}` });
  });

  const clearAll = () => {
    setQueryInput("");
    setSearchParams({});
  };

  const selectCls =
    "w-full rounded-lg border border-line bg-surface px-2 py-2 text-sm text-ink outline-none transition-colors focus:border-accent focus:ring-2 focus:ring-accent/20";
  const labelCls = "mb-1 block text-xs font-medium text-muted";

  return (
    <div className="space-y-5">
      <div>
        <h1 className="text-2xl font-bold tracking-tight text-ink">Search Jobs</h1>
        <p className="mt-1 text-sm text-muted">
          Search by title, company, skills, or keywords — then narrow it down
          with filters.
        </p>
      </div>

      <form
        onSubmit={(e) => {
          e.preventDefault();
          updateParams({ q: queryInput.trim() });
        }}
        className="flex gap-2"
        role="search"
      >
        <div className="relative flex-1">
          <SearchIcon className="absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-muted" />
          <input
            value={queryInput}
            onChange={(e) => setQueryInput(e.target.value)}
            placeholder="Python Developer, Django, React…"
            aria-label="Search jobs"
            className="w-full rounded-lg border border-line bg-surface py-2.5 pl-10 pr-3 text-sm text-ink outline-none transition-colors placeholder:text-muted focus:border-accent focus:ring-2 focus:ring-accent/20"
          />
        </div>
        <button type="submit" className="rounded-lg bg-emerald-600 px-5 py-2.5 text-sm font-medium text-white transition-colors hover:bg-emerald-700">
          Search
        </button>
      </form>

      {/* Active filters as removable chips */}
      {activeChips.length > 0 && (
        <div className="flex flex-wrap items-center gap-2" aria-label="Active filters">
          {activeChips.map((chip) => (
            <Chip
              key={chip.key}
              label={chip.label}
              onRemove={() => {
                if (chip.key === "q") {
                  setQueryInput("");
                  updateParams({ q: "" });
                } else {
                  updateParams({ [chip.key]: "" });
                }
              }}
            />
          ))}
          <button
            type="button"
            onClick={clearAll}
            className="flex items-center gap-1 text-xs font-medium text-accent-ink hover:underline"
          >
            <X className="h-3 w-3" /> Clear all
          </button>
        </div>
      )}

      <div className="grid gap-5 lg:grid-cols-[248px_1fr]">
        <aside
          className={`h-fit rounded-xl border border-line bg-surface p-4 shadow-sm lg:sticky lg:top-[65px] ${
            filtersOpen ? "block" : "hidden lg:block"
          }`}
        >
          <div className="mb-3 flex items-center justify-between">
            <h2 className="text-sm font-semibold text-ink">Filters</h2>
            {activeChips.length > 0 && (
              <button
                type="button"
                onClick={clearAll}
                className="flex items-center gap-1 text-xs font-medium text-accent-ink hover:underline"
              >
                <X className="h-3 w-3" /> Clear all
              </button>
            )}
          </div>
          <div className="space-y-4">
            <label className="block">
              <span className={labelCls}>Category</span>
              <select value={filters.category} onChange={(e) => updateParams({ category: e.target.value })} className={selectCls}>
                <option value="">All categories</option>
                {CATEGORIES.map((c) => (
                  <option key={c} value={c}>{c}</option>
                ))}
              </select>
            </label>
            <label className="block">
              <span className={labelCls}>Job type</span>
              <select value={filters.job_type} onChange={(e) => updateParams({ job_type: e.target.value })} className={selectCls}>
                <option value="">All types</option>
                {JOB_TYPES.map((t) => (
                  <option key={t.value} value={t.value}>{t.label}</option>
                ))}
              </select>
            </label>
            <label className="block">
              <span className={labelCls}>Experience level</span>
              <select value={filters.experience_level} onChange={(e) => updateParams({ experience_level: e.target.value })} className={selectCls}>
                <option value="">All levels</option>
                {EXPERIENCE.map((x) => (
                  <option key={x} value={x}>{x}</option>
                ))}
              </select>
            </label>
            <label className="block">
              <span className={labelCls}>Work arrangement</span>
              <select value={filters.work_arrangement} onChange={(e) => updateParams({ work_arrangement: e.target.value })} className={selectCls}>
                <option value="">Any arrangement</option>
                {ARRANGEMENTS.map((a) => (
                  <option key={a} value={a}>{a}</option>
                ))}
              </select>
            </label>
            <label className="block">
              <span className={labelCls}>Location</span>
              <input
                value={filters.location}
                onChange={(e) => updateParams({ location: e.target.value })}
                placeholder="Kathmandu, Remote…"
                className={selectCls}
              />
            </label>
            <label className="block">
              <span className={labelCls}>Source</span>
              <select value={filters.source} onChange={(e) => updateParams({ source: e.target.value })} className={selectCls}>
                <option value="">All sources</option>
                {sources.map((s) => (
                  <option key={s.id} value={s.source_name}>{s.source_name}</option>
                ))}
              </select>
            </label>
            <label className="block">
              <span className={labelCls}>Posted after</span>
              <input type="date" value={filters.posted_after} onChange={(e) => updateParams({ posted_after: e.target.value })} className={selectCls} />
            </label>
            <label className="block">
              <span className={labelCls}>Deadline before</span>
              <input type="date" value={filters.deadline_before} onChange={(e) => updateParams({ deadline_before: e.target.value })} className={selectCls} />
            </label>
          </div>
        </aside>

        <section>
          <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
            <p className="text-sm text-ink-2" aria-live="polite">
              {loading
                ? "Searching…"
                : `${count} job${count === 1 ? "" : "s"} found${q ? ` for “${q}”` : ""}`}
            </p>
            <div className="flex items-center gap-2">
              <button
                type="button"
                onClick={() => setFiltersOpen((v) => !v)}
                aria-expanded={filtersOpen}
                className="flex items-center gap-1.5 rounded-lg border border-line bg-surface px-3 py-1.5 text-sm font-medium text-ink-2 transition-colors hover:border-accent hover:text-accent-ink lg:hidden"
              >
                <SlidersHorizontal className="h-4 w-4" />
                Filters
                {activeChips.length > 0 && (
                  <span className="rounded-full bg-accent-soft px-1.5 text-xs font-semibold text-accent-ink">
                    {activeChips.length}
                  </span>
                )}
              </button>
              <label className="flex items-center gap-2 text-sm text-ink-2">
                Sort by
                <select
                  value={filters.sort}
                  onChange={(e) => updateParams({ sort: e.target.value })}
                  className="rounded-lg border border-line bg-surface px-2 py-1.5 text-sm text-ink outline-none focus:border-accent"
                >
                  {SORTS.map((s) => (
                    <option key={s.value} value={s.value}>{s.label}</option>
                  ))}
                </select>
              </label>
            </div>
          </div>

          {error && <ErrorBanner message={`Search failed: ${error}`} />}

          {loading ? (
            <div className="grid gap-3">
              <Skeleton className="h-40" />
              <Skeleton className="h-40" />
              <Skeleton className="h-40" />
            </div>
          ) : jobs.length === 0 && !error ? (
            <EmptyState
              icon={SearchIcon}
              title="No jobs match"
              body="Try a different search term or clear some filters."
              action={
                activeChips.length > 0 ? (
                  <button
                    type="button"
                    onClick={clearAll}
                    className="rounded-lg bg-emerald-600 px-4 py-2 text-sm font-medium text-white hover:bg-emerald-700"
                  >
                    Clear all filters
                  </button>
                ) : null
              }
            />
          ) : (
            <div className="grid gap-3">
              {jobs.map((job) => (
                <JobCard key={job.id} job={job} saved={savedMap.has(job.id)} onToggleSave={handleToggleSave} onQuickView={setQuickView} />
              ))}
            </div>
          )}

          <div className="mt-4">
            <Pagination count={count} page={page} pageSize={20} onPage={(p) => updateParams({ page: String(p) }, false)} />
          </div>
        </section>
      </div>

      <QuickView
        job={quickView}
        open={!!quickView}
        onClose={() => setQuickView(null)}
        saved={quickView ? savedMap.has(quickView.id) : false}
        onToggleSave={handleToggleSave}
      />
    </div>
  );
}
