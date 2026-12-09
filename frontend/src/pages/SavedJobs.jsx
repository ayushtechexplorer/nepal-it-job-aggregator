import { Bookmark, Search as SearchIcon, Trash2 } from "lucide-react";
import { useCallback, useEffect, useMemo, useState } from "react";
import { api, formatDate } from "../api/client";
import JobCard from "../components/JobCard";
import { EmptyState, ErrorBanner, Skeleton } from "../components/ui";
import { useToast } from "../context/ToastContext";
import { useApiError } from "../hooks";

// Categories come from GET /api/meta/ (backend JobCategory) —
// never a hardcoded copy here: this list duplicated FilterBar's
// and drifted once already (see FilterBar.jsx).
export default function SavedJobs() {
  const [rows, setRows] = useState([]);
  const [loading, setLoading] = useState(true);
  const [query, setQuery] = useState("");
  const [category, setCategory] = useState("");
  const [meta, setMeta] = useState(null);
  const { error, showError } = useApiError();
  const { toast } = useToast();

  const load = useCallback(async () => {
    setLoading(true);
    try {
      const data = await api.getBookmarks({ page_size: 100 });
      setRows(data.results || []);
    } catch (err) {
      showError(err);
    } finally {
      setLoading(false);
    }
  }, [showError]);

  useEffect(() => {
    load();
    api.getMeta().then(setMeta).catch(() => {});
  }, [load]);

  const remove = async (row) => {
    try {
      await api.deleteBookmark(row.id);
      setRows((prev) => prev.filter((r) => r.id !== row.id));
      toast("Removed from saved jobs.", "success");
    } catch (err) {
      showError(err);
    }
  };

  const filtered = useMemo(() => {
    const q = query.trim().toLowerCase();
    return rows.filter((row) => {
      if (category && row.job.job_category !== category) return false;
      if (!q) return true;
      const hay = `${row.job.title} ${row.job.company_name}`.toLowerCase();
      return hay.includes(q);
    });
  }, [rows, query, category]);

  return (
    <div className="space-y-5">
      <div>
        <h1 className="text-2xl font-bold tracking-tight text-ink">Saved Jobs</h1>
        <p className="mt-1 text-sm text-muted">
          Jobs you bookmarked. Removing one here only removes the bookmark —
          the listing stays in the database.
        </p>
      </div>

      {error && <ErrorBanner message={error} />}

      <div className="flex flex-wrap items-center gap-2">
        <div className="relative min-w-52 flex-1">
          <SearchIcon className="absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-muted" />
          <input
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            placeholder="Search saved jobs…"
            aria-label="Search saved jobs"
            className="w-full rounded-lg border border-line bg-surface py-2 pl-9 pr-3 text-sm text-ink outline-none placeholder:text-muted focus:border-accent focus:ring-2 focus:ring-accent/20"
          />
        </div>
        <label className="flex items-center gap-2 text-sm text-ink-2">
          Category
          <select
            value={category}
            onChange={(e) => setCategory(e.target.value)}
            className="rounded-lg border border-line bg-surface px-2 py-2 text-sm text-ink outline-none focus:border-accent"
          >
            <option value="">All categories</option>
            {(meta?.categories || []).map((c) => (
              <option key={c} value={c}>{c}</option>
            ))}
          </select>
        </label>
        <span className="text-sm text-muted" aria-live="polite">
          {filtered.length} of {rows.length} saved
        </span>
      </div>

      {loading ? (
        <div className="grid gap-3">
          <Skeleton className="h-40" />
          <Skeleton className="h-40" />
        </div>
      ) : rows.length === 0 ? (
        <EmptyState
          icon={Bookmark}
          title="No saved jobs yet"
          body="Use the bookmark button on any job card to save it here."
        />
      ) : filtered.length === 0 ? (
        <EmptyState
          icon={SearchIcon}
          title="No saved jobs match"
          body="Try a different search term or category."
        />
      ) : (
        <div className="grid gap-3">
          {filtered.map((row) => (
            <div key={row.id} className="relative">
              <JobCard job={row.job} saved onToggleSave={() => remove(row)} />
              <div className="flex items-center justify-between rounded-b-xl border border-t-0 border-line bg-surface-2 px-5 py-2 text-xs text-muted">
                <span>
                  Saved {formatDate(row.saved_at)}
                  {row.notes ? ` — ${row.notes}` : ""}
                </span>
                <button
                  type="button"
                  onClick={() => remove(row)}
                  className="flex items-center gap-1 font-medium text-danger hover:underline"
                >
                  <Trash2 className="h-3.5 w-3.5" /> Remove
                </button>
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
