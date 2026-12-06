import { Search as SearchIcon, X } from "lucide-react";
import { useCallback, useEffect, useMemo, useState } from "react";
import { useSearchParams } from "react-router-dom";
import { api } from "../api/client";
import JobCard from "../components/JobCard";
import Pagination from "../components/Pagination";
import { useApiError, useBookmarks } from "../hooks";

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
  const [jobs, setJobs] = useState([]);
  const [count, setCount] = useState(0);
  const [loading, setLoading] = useState(false);
  const [sources, setSources] = useState([]);
  const { error, showError, setError } = useApiError();
  const { savedMap, toggleSave } = useBookmarks();

  useEffect(() => {
    setQueryInput(q);
  }, [q]);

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

  const submitSearch = (e) => {
    e.preventDefault();
    updateParams({ q: queryInput.trim() });
  };

  const hasActiveFilters = Object.entries(filters).some(
    ([key, value]) => value && !(key === "sort" && value === "newest"),
  );

  return (
    <div className="space-y-5">
      <div>
        <h1 className="text-2xl font-bold text-stone-900">Search Jobs</h1>
        <p className="mt-1 text-sm text-stone-500">
          Search by title, company, skills, or keywords — then narrow it down
          with filters.
        </p>
      </div>

      <form onSubmit={submitSearch} className="flex gap-2">
        <div className="relative flex-1">
          <SearchIcon className="absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-stone-400" />
          <input
            value={queryInput}
            onChange={(e) => setQueryInput(e.target.value)}
            placeholder="Python Developer, Django, React…"
            aria-label="Search jobs"
            className="w-full rounded-md border border-stone-300 bg-white py-2.5 pl-10 pr-3 text-sm outline-none focus:border-green-600 focus:ring-1 focus:ring-green-600"
          />
        </div>
        <button type="submit" className="rounded-md bg-green-600 px-5 py-2.5 text-sm font-medium text-white hover:bg-green-700">
          Search
        </button>
      </form>

      <div className="grid gap-5 lg:grid-cols-[240px_1fr]">
        <aside className="h-fit rounded-lg border border-stone-200 bg-white p-4 shadow-sm lg:sticky lg:top-4">
          <div className="mb-3 flex items-center justify-between">
            <h2 className="text-sm font-semibold text-stone-900">Filters</h2>
            {hasActiveFilters && (
              <button
                type="button"
                onClick={() => {
                  setSearchParams(q ? { q } : {});
                }}
                className="flex items-center gap-1 text-xs font-medium text-green-700 hover:underline"
              >
                <X className="h-3 w-3" /> Clear all
              </button>
            )}
          </div>
          <div className="space-y-4">
            <label className="block">
              <span className="mb-1 block text-xs font-medium text-stone-500">Category</span>
              <select
                value={filters.category}
                onChange={(e) => updateParams({ category: e.target.value })}
                className="w-full rounded-md border border-stone-300 bg-white px-2 py-2 text-sm"
              >
                <option value="">All categories</option>
                {CATEGORIES.map((c) => (
                  <option key={c} value={c}>{c}</option>
                ))}
              </select>
            </label>
            <label className="block">
              <span className="mb-1 block text-xs font-medium text-stone-500">Job type</span>
              <select
                value={filters.job_type}
                onChange={(e) => updateParams({ job_type: e.target.value })}
                className="w-full rounded-md border border-stone-300 bg-white px-2 py-2 text-sm"
              >
                <option value="">All types</option>
                {JOB_TYPES.map((t) => (
                  <option key={t.value} value={t.value}>{t.label}</option>
                ))}
              </select>
            </label>
            <label className="block">
              <span className="mb-1 block text-xs font-medium text-stone-500">Experience level</span>
              <select
                value={filters.experience_level}
                onChange={(e) => updateParams({ experience_level: e.target.value })}
                className="w-full rounded-md border border-stone-300 bg-white px-2 py-2 text-sm"
              >
                <option value="">All levels</option>
                {EXPERIENCE.map((x) => (
                  <option key={x} value={x}>{x}</option>
                ))}
              </select>
            </label>
            <label className="block">
              <span className="mb-1 block text-xs font-medium text-stone-500">Work arrangement</span>
              <select
                value={filters.work_arrangement}
                onChange={(e) => updateParams({ work_arrangement: e.target.value })}
                className="w-full rounded-md border border-stone-300 bg-white px-2 py-2 text-sm"
              >
                <option value="">Any arrangement</option>
                {ARRANGEMENTS.map((a) => (
                  <option key={a} value={a}>{a}</option>
                ))}
              </select>
            </label>
            <label className="block">
              <span className="mb-1 block text-xs font-medium text-stone-500">Location</span>
              <input
                value={filters.location}
                onChange={(e) => updateParams({ location: e.target.value })}
                placeholder="Kathmandu, Remote…"
                className="w-full rounded-md border border-stone-300 bg-white px-2 py-2 text-sm outline-none focus:border-green-600"
              />
            </label>
            <label className="block">
              <span className="mb-1 block text-xs font-medium text-stone-500">Source</span>
              <select
                value={filters.source}
                onChange={(e) => updateParams({ source: e.target.value })}
                className="w-full rounded-md border border-stone-300 bg-white px-2 py-2 text-sm"
              >
                <option value="">All sources</option>
                {sources.map((s) => (
                  <option key={s.id} value={s.source_name}>{s.source_name}</option>
                ))}
              </select>
            </label>
            <label className="block">
              <span className="mb-1 block text-xs font-medium text-stone-500">Posted after</span>
              <input
                type="date"
                value={filters.posted_after}
                onChange={(e) => updateParams({ posted_after: e.target.value })}
                className="w-full rounded-md border border-stone-300 bg-white px-2 py-2 text-sm"
              />
            </label>
            <label className="block">
              <span className="mb-1 block text-xs font-medium text-stone-500">Deadline before</span>
              <input
                type="date"
                value={filters.deadline_before}
                onChange={(e) => updateParams({ deadline_before: e.target.value })}
                className="w-full rounded-md border border-stone-300 bg-white px-2 py-2 text-sm"
              />
            </label>
          </div>
        </aside>

        <section>
          <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
            <p className="text-sm text-stone-600" aria-live="polite">
              {loading
                ? "Searching…"
                : `${count} job${count === 1 ? "" : "s"} found${q ? ` for “${q}”` : ""}`}
            </p>
            <label className="flex items-center gap-2 text-sm text-stone-600">
              Sort by
              <select
                value={filters.sort}
                onChange={(e) => updateParams({ sort: e.target.value })}
                className="rounded-md border border-stone-300 bg-white px-2 py-1.5 text-sm"
              >
                {SORTS.map((s) => (
                  <option key={s.value} value={s.value}>{s.label}</option>
                ))}
              </select>
            </label>
          </div>

          {error && (
            <div className="mb-3 rounded-md border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-800">
              Search failed: {error}
            </div>
          )}

          {!loading && jobs.length === 0 && !error && (
            <p className="rounded-lg border border-dashed border-stone-300 bg-white p-6 text-sm text-stone-500">
              No jobs match. Try a different search term or clear some filters.
            </p>
          )}

          <div className="grid gap-3">
            {jobs.map((job) => (
              <JobCard key={job.id} job={job} saved={savedMap.has(job.id)} onToggleSave={toggleSave} />
            ))}
          </div>

          <div className="mt-4">
            <Pagination count={count} page={page} pageSize={20} onPage={(p) => updateParams({ page: String(p) }, false)} />
          </div>
        </section>
      </div>
    </div>
  );
}
