import { X } from "lucide-react";
import { useCallback, useEffect, useMemo, useState } from "react";
import { useSearchParams } from "react-router-dom";
import { api } from "../api/client";
import FilterBar from "../components/FilterBar";
import JobCard from "../components/JobCard";
import Pagination from "../components/Pagination";
import QuickView from "../components/QuickView";
import { Chip, EmptyState, ErrorBanner, Skeleton } from "../components/ui";
import { useToast } from "../context/ToastContext";
import { useApiError, useBookmarks } from "../hooks";

const SORTS = [
  { value: "newest", label: "Newest first" },
  { value: "oldest", label: "Oldest first" },
  { value: "deadline", label: "Deadline approaching" },
];
const PAGE_SIZE = 12;

// The Job type / Experience / Arrangement dropdowns were removed from
// the UI at the user's request, but their URL params still work (the
// dashboard stat cards link here with them, and the backend still
// filters on them) — so they stay in the filter state and the chips.
// There is no search box: the dropdown filters do the narrowing.
const EMPTY_FILTERS = {
  category: "",
  job_type: "",
  experience_level: "",
  work_arrangement: "",
  location: "",
  sort: "newest",
};

const FILTER_LABELS = {
  category: "Category",
  job_type: "Type",
  experience_level: "Experience",
  work_arrangement: "Arrangement",
  location: "Location",
};

function readParams(searchParams) {
  const f = { ...EMPTY_FILTERS };
  Object.keys(EMPTY_FILTERS).forEach((key) => {
    const v = searchParams.get(key);
    if (v) f[key] = v;
  });
  return {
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
  } else {
    arr.sort((a, b) =>
      dateOf(a) > dateOf(b) ? -1 : dateOf(a) < dateOf(b) ? 1 : b.id - a.id,
    );
  }
  return arr;
}

/** Fetch the full matching list client-side (merged + de-duplicated +
    sorted) when the API cannot do it in one call: the Nepali toggle
    fetches per source (the API filters by one source at a time).
    `nepaliSources` is the list of Nepali source names derived from
    the API (Source.is_nepali / GET /api/meta/) — never hardcoded:
    a hardcoded copy hid three sources in Dec 2026.
    Lalitpur and Bhaktapur are separate location values now, so no
    valley merge is needed. */
async function fetchMergedJobs(filters, nepaliSources) {
  const base = {};
  ["category", "job_type", "experience_level", "work_arrangement"].forEach(
    (key) => {
      if (filters[key]) base[key] = filters[key];
    },
  );
  const locations = filters.location ? [filters.location] : [""];
  // With the toggle on, fetch each Nepali source separately (the
  // API filters by one source at a time); with it off, one call
  // with no source filter. Source names never surface in the UI.
  const sources = nepaliSources ? nepaliSources : [""];
  const out = [];
  for (const name of sources) {
    for (const loc of locations) {
      let page = 1;
      for (;;) {
        const params = { ...base, page, page_size: 100 };
        if (name) params.source = name;
        if (loc) params.location = loc;
        const data = await api.listJobs(params);
        out.push(...(data.results || []));
        if (!data.next || page >= 10) break;
        page += 1;
      }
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
  const { filters, page, nepali } = useMemo(
    () => readParams(searchParams),
    [searchParams],
  );
  const [jobs, setJobs] = useState([]);
  const [count, setCount] = useState(0);
  const [loading, setLoading] = useState(false);
  const [sources, setSources] = useState([]);
  const [sourcesLoaded, setSourcesLoaded] = useState(false);
  const [meta, setMeta] = useState(null);
  const [quickView, setQuickView] = useState(null);
  const { error, showError, setError } = useApiError();
  const { savedMap, toggleSave } = useBookmarks();
  const { toast } = useToast();

  // The Nepali source names, derived from the API (Source.is_nepali,
  // backed by backend/jobs/models.py NEPALI_SOURCE_NAMES) — the
  // toggle must never fall back to a hardcoded list.
  const nepaliSources = useMemo(() => {
    const names = new Set(meta?.nepali_sources || []);
    return sources
      .filter((s) => s.is_nepali === true || names.has(s.source_name))
      .map((s) => s.source_name);
  }, [sources, meta]);
  // Job-type labels for the filter chips, from GET /api/meta/.
  const jobTypes = meta?.job_types || [];

  useEffect(() => {
    api
      .getSources()
      .then((data) => setSources(data.results || []))
      .catch(() => {})
      .finally(() => setSourcesLoaded(true));
    api.getMeta().then(setMeta).catch(() => {});
  }, []);

  const fetchJobs = useCallback(async () => {
    // With the toggle on, the per-source fetch needs the Nepali list
    // from the API first — fetching with an empty list would show
    // zero jobs for a beat. Wait for the sources to load instead.
    if (nepali && !sourcesLoaded) return;
    setLoading(true);
    setError("");
    try {
      // Client-side merge when the API can't do it in one call:
      // Nepali toggle (per-source fetches).
      if (nepali) {
        const all = await fetchMergedJobs(filters, nepaliSources);
        setCount(all.length);
        // Clamp the page so a short list never shows an empty page.
        const totalPages = Math.max(1, Math.ceil(all.length / PAGE_SIZE));
        const safePage = Math.min(page, totalPages);
        setJobs(all.slice((safePage - 1) * PAGE_SIZE, safePage * PAGE_SIZE));
      } else {
        const params = { page, page_size: PAGE_SIZE, sort: filters.sort };
        Object.entries(filters).forEach(([key, value]) => {
          if (key !== "sort" && value) params[key] = value;
        });
        const data = await api.listJobs(params);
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
  }, [filters, page, nepali, nepaliSources, sourcesLoaded, setError, showError]);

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
    updateParams({ nepali: on ? "" : "0" });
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
  Object.entries(filters).forEach(([key, value]) => {
    if (!value || (key === "sort" && value === "newest")) return;
    const label =
      key === "job_type"
        ? jobTypes.find((t) => t.value === value)?.label || value
        : value;
    activeChips.push({ key, label: `${FILTER_LABELS[key]}: ${label}` });
  });

  // Clear All clears the filters but keeps the listing scope
  // (the Nepali toggle) as the user set it.
  const clearAll = () => {
    setSearchParams(nepali ? {} : { nepali: "0" });
  };

  return (
    <div className="space-y-5">
      <div>
        <h1 className="text-2xl font-bold tracking-tight text-ink">Job Listings</h1>
        <p className="mt-1 text-sm text-muted">
          Browse IT jobs and internships — narrow them down with the filters
          below.
        </p>
      </div>

      {/* Filters shown directly beneath the heading. */}
      <FilterBar
        filters={filters}
        onChange={(patch) => updateParams(patch)}
        nepali={nepali}
        onToggleNepali={handleToggleNepali}
        meta={meta}
      />

      {/* Active filters as removable chips */}
      {activeChips.length > 0 && (
        <div className="flex flex-wrap items-center gap-2" aria-label="Active filters">
          {activeChips.map((chip) => (
            <Chip
              key={chip.key}
              label={chip.label}
              onRemove={() => updateParams({ [chip.key]: "" })}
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
              ? "Loading…"
              : `${count} job${count === 1 ? "" : "s"} found${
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

        {error && <ErrorBanner message={`Could not load jobs: ${error}`} />}

        {loading ? (
          <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
            <Skeleton className="h-72" />
            <Skeleton className="h-72" />
            <Skeleton className="h-72" />
            <Skeleton className="h-72" />
            <Skeleton className="h-72" />
            <Skeleton className="h-72" />
          </div>
        ) : jobs.length === 0 && !error ? (
          <EmptyState
            title="No jobs match"
            body={
              nepali
                ? "No Nepali-company jobs match these filters. Try clearing some filters, or turn off “Nepali companies only” to see all sources."
                : "Try clearing some filters."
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
          <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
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
