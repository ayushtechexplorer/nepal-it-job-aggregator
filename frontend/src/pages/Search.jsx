import { Search as SearchIcon, X } from "lucide-react";
import { useCallback, useEffect, useMemo, useState } from "react";
import { useSearchParams } from "react-router-dom";
import { api } from "../api/client";
import FilterBar, { NEPALI_SOURCES } from "../components/FilterBar";
import JobCard from "../components/JobCard";
import Pagination from "../components/Pagination";
import QuickView from "../components/QuickView";
import { Chip, EmptyState, ErrorBanner, Skeleton } from "../components/ui";
import { useToast } from "../context/ToastContext";
import { useApiError, useBookmarks, useDebounce } from "../hooks";

const JOB_TYPES = [
  { value: "full-time", label: "Full-time" },
  { value: "part-time", label: "Part-time" },
  { value: "internship", label: "Internship" },
  { value: "contract", label: "Contract" },
  { value: "not specified", label: "Not specified" },
];
const SORTS = [
  { value: "newest", label: "Newest first" },
  { value: "oldest", label: "Oldest first" },
  { value: "deadline", label: "Deadline approaching" },
  { value: "relevant", label: "Most relevant" },
];
const PAGE_SIZE = 20;

// The Job type / Experience / Arrangement dropdowns were removed from
// the UI at the user's request, but their URL params still work (the
// dashboard stat cards link here with them, and the backend still
// filters on them) — so they stay in the filter state and the chips.
const EMPTY_FILTERS = {
  category: "",
  job_type: "",
  experience_level: "",
  work_arrangement: "",
  location: "",
  source: "",
  sort: "newest",
};

const FILTER_LABELS = {
  category: "Category",
  job_type: "Type",
  experience_level: "Experience",
  work_arrangement: "Arrangement",
  location: "Location",
  source: "Source",
};

function readParams(searchParams) {
  const f = { ...EMPTY_FILTERS };
  Object.keys(EMPTY_FILTERS).forEach((key) => {
    const v = searchParams.get(key);
    if (v) f[key] = v;
  });
  return {
    q: searchParams.get("q") || "",
    filters: f,
    page: Number(searchParams.get("page") || 1),
    // Nepali companies only is ON by default; ?nepali=0 turns it off.
    nepali: searchParams.get("nepali") !== "0",
  };
}

const dateOf = (job) => job.posted_date || job.collected_at || "";

function sortJobsClient(jobs, sort) {
  const arr = [...jobs];
  if (sort === "oldest") {
    arr.sort((a, b) =>
      dateOf(a) < dateOf(b) ? -1 : dateOf(a) > dateOf(b) ? 1 : a.id - b.id,
    );
  } else if (sort === "deadline") {
    arr.sort((a, b) => {
      const da = a.deadline || "9999";
      const db = b.deadline || "9999";
      return da < db ? -1 : da > db ? 1 : 0;
    });
  } else if (sort === "relevant") {
    // Keep the API's relevance order within each source.
  } else {
    arr.sort((a, b) =>
      dateOf(a) > dateOf(b) ? -1 : dateOf(a) < dateOf(b) ? 1 : b.id - a.id,
    );
  }
  return arr;
}

/** Nepali portals only, fetched per source (the API filters by one
    source at a time) and merged, de-duplicated and sorted here. */
async function fetchNepaliJobs(q, filters) {
  const base = {};
  ["category", "job_type", "experience_level", "work_arrangement", "location"].forEach(
    (key) => {
      if (filters[key]) base[key] = filters[key];
    },
  );
  const out = [];
  // A chosen Nepali source narrows to that source alone; otherwise all three.
  const names = filters.source ? [filters.source] : NEPALI_SOURCES;
  for (const name of names) {
    let page = 1;
    for (;;) {
      const params = { ...base, source: name, page, page_size: 100 };
      const data = q
        ? await api.searchJobs(q, params)
        : await api.listJobs(params);
      out.push(...(data.results || []));
      if (!data.next || page >= 10) break;
      page += 1;
    }
  }
  const seen = new Set();
  const deduped = out.filter((job) =>
    seen.has(job.id) ? false : (seen.add(job.id), true),
  );
  return sortJobsClient(deduped, filters.sort);
}

export default function Search() {
  const [searchParams, setSearchParams] = useSearchParams();
  const { q, filters, page, nepali } = useMemo(
    () => readParams(searchParams),
    [searchParams],
  );
  const [queryInput, setQueryInput] = useState(q);
  const debouncedQuery = useDebounce(queryInput, 300);
  const [jobs, setJobs] = useState([]);
  const [count, setCount] = useState(0);
  const [loading, setLoading] = useState(false);
  const [sources, setSources] = useState([]);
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
    try {
      if (nepali) {
        const all = await fetchNepaliJobs(q.trim(), filters);
        setCount(all.length);
        // Clamp the page so a short Nepali list never shows an empty page.
        const totalPages = Math.max(1, Math.ceil(all.length / PAGE_SIZE));
        const safePage = Math.min(page, totalPages);
        setJobs(all.slice((safePage - 1) * PAGE_SIZE, safePage * PAGE_SIZE));
      } else {
        const params = { page, sort: filters.sort };
        Object.entries(filters).forEach(([key, value]) => {
          if (key !== "sort" && value) params[key] = value;
        });
        const data = q.trim()
          ? await api.searchJobs(q.trim(), params)
          : await api.listJobs(params);
        setJobs(data.results || []);
        setCount(data.count || 0);
      }
    } catch (err) {
      showError(err);
      setJobs([]);
      setCount(0);
    } finally {
      setLoading(false);
    }
  }, [q, filters, page, nepali, setError, showError]);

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

  const handleToggleNepali = (on) => {
    const patch = { nepali: on ? "" : "0" };
    // A non-Nepali source makes no sense with the toggle on.
    if (on && filters.source && !NEPALI_SOURCES.includes(filters.source)) {
      patch.source = "";
    }
    updateParams(patch);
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

  // Clear All clears the search and filters but keeps the listing scope
  // (the Nepali toggle) as the user set it.
  const clearAll = () => {
    setQueryInput("");
    setSearchParams(nepali ? {} : { nepali: "0" });
  };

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

      {/* Filters shown directly beneath the search input. */}
      <FilterBar
        filters={filters}
        onChange={(patch) => updateParams(patch)}
        nepali={nepali}
        onToggleNepali={handleToggleNepali}
        sources={sources}
      />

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

      <section>
        <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
          <p className="text-sm text-ink-2" aria-live="polite">
            {loading
              ? "Searching…"
              : `${count} job${count === 1 ? "" : "s"} found${q ? ` for “${q}”` : ""}${
                  nepali ? " from Nepali companies" : ""
                }`}
          </p>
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
            body={
              nepali
                ? "No Nepali-company jobs match. Try a different search term, clear some filters, or turn off “Nepali companies only” to see all sources."
                : "Try a different search term or clear some filters."
            }
            action={
              activeChips.length > 0 || nepali ? (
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
          <Pagination count={count} page={page} pageSize={PAGE_SIZE} onPage={(p) => updateParams({ page: String(p) }, false)} />
        </div>
      </section>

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
