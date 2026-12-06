import { ChevronDown, ScrollText, Search as SearchIcon } from "lucide-react";
import { useEffect, useMemo, useState } from "react";
import { useSearchParams } from "react-router-dom";
import { api, formatDate, formatDateTime } from "../api/client";
import Pagination from "../components/Pagination";
import { Badge, EmptyState, ErrorBanner, Skeleton } from "../components/ui";
import { useApiError } from "../hooks";

const STATUS_TONE = {
  success: "green",
  partial: "amber",
  failed: "red",
  blocked: "red",
  skipped: "stone",
};

const PAGE_SIZE = 20;

export default function ScraperLogs() {
  const [searchParams, setSearchParams] = useSearchParams();
  const [logs, setLogs] = useState([]);
  const [sources, setSources] = useState([]);
  const [loading, setLoading] = useState(true);
  const [sourceFilter, setSourceFilter] = useState(searchParams.get("source") || "");
  const [statusFilter, setStatusFilter] = useState("");
  const [textFilter, setTextFilter] = useState("");
  const [rangeFilter, setRangeFilter] = useState("30");
  const [expanded, setExpanded] = useState(null);
  const [page, setPage] = useState(1);
  const { error, showError } = useApiError();

  useEffect(() => {
    api.getSources().then((data) => setSources(data.results || [])).catch(() => {});
  }, []);

  useEffect(() => {
    let alive = true;
    setLoading(true);
    api
      .fetchAllLogs()
      .then((list) => alive && setLogs(list))
      .catch((err) => alive && showError(err))
      .finally(() => alive && setLoading(false));
    return () => {
      alive = false;
    };
  }, [showError]);

  // Keep the URL in sync when the source filter changes (Sources page
  // links here with ?source=<id>).
  const applySourceFilter = (value) => {
    setSourceFilter(value);
    setPage(1);
    const next = new URLSearchParams(searchParams);
    if (value) next.set("source", value);
    else next.delete("source");
    setSearchParams(next);
  };

  const sourceName = useMemo(() => {
    const map = new Map();
    sources.forEach((s) => map.set(s.id, s.source_name));
    return (id) => map.get(id) || `Source #${id}`;
  }, [sources]);

  const filtered = useMemo(() => {
    const now = Date.now();
    const rangeMs =
      rangeFilter === "all" ? Infinity : Number(rangeFilter) * 24 * 3600 * 1000;
    return logs.filter((log) => {
      if (sourceFilter && String(log.source) !== String(sourceFilter)) return false;
      if (statusFilter && log.status !== statusFilter) return false;
      if (rangeMs !== Infinity && now - new Date(log.start_time).getTime() > rangeMs) return false;
      if (textFilter) {
        const hay = `${sourceName(log.source)} ${log.error_message || ""} ${log.status}`.toLowerCase();
        if (!hay.includes(textFilter.toLowerCase())) return false;
      }
      return true;
    });
  }, [logs, sourceFilter, statusFilter, textFilter, rangeFilter, sourceName]);

  // Summary strip: real numbers from the last 7 days of logs.
  const summary = useMemo(() => {
    const week = logs.filter(
      (l) => Date.now() - new Date(l.start_time).getTime() <= 7 * 24 * 3600 * 1000,
    );
    return {
      runs: week.length,
      added: week.reduce((s, l) => s + (l.jobs_added || 0), 0),
      failed: week.filter((l) => l.status === "failed" || l.status === "blocked").length,
    };
  }, [logs]);

  const totalPages = Math.max(1, Math.ceil(filtered.length / PAGE_SIZE));
  const pageLogs = filtered.slice((page - 1) * PAGE_SIZE, page * PAGE_SIZE);

  // Timeline: group the current page by day, newest first.
  const groups = useMemo(() => {
    const out = [];
    pageLogs.forEach((log) => {
      const day = (log.start_time || "").slice(0, 10);
      const last = out[out.length - 1];
      if (last && last.day === day) last.logs.push(log);
      else out.push({ day, logs: [log] });
    });
    return out;
  }, [pageLogs]);

  const selectCls =
    "rounded-lg border border-line bg-surface px-2 py-1.5 text-sm text-ink outline-none focus:border-accent";

  return (
    <div className="space-y-5">
      <div>
        <h1 className="text-2xl font-bold tracking-tight text-ink">Scraper Logs</h1>
        <p className="mt-1 text-sm text-muted">
          Every collection attempt, newest first — what was found, what was
          added, what was skipped as a duplicate, and what failed.
        </p>
      </div>

      {error && <ErrorBanner message={error} />}

      <div className="grid grid-cols-3 gap-3">
        {[
          { label: "Runs (7 days)", value: summary.runs },
          { label: "Jobs added (7 days)", value: summary.added },
          { label: "Failed runs (7 days)", value: summary.failed },
        ].map((s) => (
          <div key={s.label} className="rounded-xl border border-line bg-surface p-4 shadow-sm">
            <p className="text-xs font-medium text-muted">{s.label}</p>
            <p className="mt-1 text-2xl font-bold tabular-nums text-ink">{s.value}</p>
          </div>
        ))}
      </div>

      <div className="flex flex-wrap items-center gap-2">
        <label className="flex items-center gap-2 text-sm text-ink-2">
          Source
          <select value={sourceFilter} onChange={(e) => applySourceFilter(e.target.value)} className={selectCls}>
            <option value="">All sources</option>
            {sources.map((s) => (
              <option key={s.id} value={s.id}>{s.source_name}</option>
            ))}
          </select>
        </label>
        <label className="flex items-center gap-2 text-sm text-ink-2">
          Status
          <select
            value={statusFilter}
            onChange={(e) => {
              setStatusFilter(e.target.value);
              setPage(1);
            }}
            className={selectCls}
          >
            <option value="">All statuses</option>
            {["success", "partial", "failed", "blocked", "skipped"].map((s) => (
              <option key={s} value={s}>{s}</option>
            ))}
          </select>
        </label>
        <label className="flex items-center gap-2 text-sm text-ink-2">
          Period
          <select
            value={rangeFilter}
            onChange={(e) => {
              setRangeFilter(e.target.value);
              setPage(1);
            }}
            className={selectCls}
          >
            <option value="1">Today</option>
            <option value="7">Last 7 days</option>
            <option value="30">Last 30 days</option>
            <option value="all">All time</option>
          </select>
        </label>
        <div className="relative min-w-52 flex-1">
          <SearchIcon className="absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-muted" />
          <input
            value={textFilter}
            onChange={(e) => {
              setTextFilter(e.target.value);
              setPage(1);
            }}
            placeholder="Search source or error message…"
            aria-label="Search logs"
            className="w-full rounded-lg border border-line bg-surface py-1.5 pl-9 pr-3 text-sm text-ink outline-none placeholder:text-muted focus:border-accent focus:ring-2 focus:ring-accent/20"
          />
        </div>
      </div>

      {loading ? (
        <div className="space-y-3">
          <Skeleton className="h-24" />
          <Skeleton className="h-24" />
        </div>
      ) : filtered.length === 0 ? (
        <EmptyState
          icon={ScrollText}
          title="No logs match these filters"
          body="Try a wider date range or clear the search."
        />
      ) : (
        <div className="space-y-6">
          {groups.map((group) => (
            <section key={group.day} aria-label={formatDate(group.day)}>
              <div className="mb-2 flex items-center gap-3">
                <h2 className="text-sm font-semibold text-ink">{formatDate(group.day)}</h2>
                <span className="h-px flex-1 bg-line" />
                <span className="text-xs text-muted">{group.logs.length} run{group.logs.length === 1 ? "" : "s"}</span>
              </div>
              <div className="overflow-hidden rounded-xl border border-line bg-surface shadow-sm">
                <div className="divide-y divide-line">
                  {group.logs.map((log) => {
                    const isOpen = expanded === log.id;
                    return (
                      <div key={log.id}>
                        <button
                          type="button"
                          onClick={() => setExpanded(isOpen ? null : log.id)}
                          aria-expanded={isOpen}
                          className="flex w-full flex-wrap items-center gap-x-4 gap-y-1 px-4 py-3 text-left text-sm transition-colors hover:bg-surface-2"
                        >
                          <span className="w-32 shrink-0 text-ink-2">{formatDateTime(log.start_time)}</span>
                          <span className="w-40 shrink-0 truncate font-medium text-ink">{sourceName(log.source)}</span>
                          <Badge tone={STATUS_TONE[log.status] || "stone"}>{log.status}</Badge>
                          <span className="text-ink-2">
                            {log.jobs_found} found · {log.jobs_added} added · {log.duplicates_found} dupes
                          </span>
                          <span className="ml-auto flex items-center gap-1 text-xs text-muted">
                            {log.duration_seconds != null ? `${log.duration_seconds}s` : "—"}
                            <ChevronDown className={`h-3.5 w-3.5 transition-transform ${isOpen ? "rotate-180" : ""}`} />
                          </span>
                        </button>
                        {isOpen && (
                          <div className="anim-fade border-t border-line bg-surface-2 px-4 py-3 text-sm">
                            <dl className="grid gap-x-6 gap-y-2 sm:grid-cols-2 lg:grid-cols-4">
                              <div>
                                <dt className="text-muted">Finished</dt>
                                <dd className="font-medium text-ink">{log.finish_time ? formatDateTime(log.finish_time) : "Still running"}</dd>
                              </div>
                              <div>
                                <dt className="text-muted">Duration</dt>
                                <dd className="font-medium text-ink">{log.duration_seconds != null ? `${log.duration_seconds} seconds` : "—"}</dd>
                              </div>
                              <div>
                                <dt className="text-muted">Errors</dt>
                                <dd className="font-medium text-ink">{log.errors}</dd>
                              </div>
                              <div>
                                <dt className="text-muted">Jobs added</dt>
                                <dd className="font-medium text-ink">{log.jobs_added} of {log.jobs_found} found</dd>
                              </div>
                            </dl>
                            {log.error_message && (
                              <p className="mt-3 rounded-lg bg-danger-soft px-3 py-2 text-xs text-danger">
                                {log.error_message}
                              </p>
                            )}
                          </div>
                        )}
                      </div>
                    );
                  })}
                </div>
              </div>
            </section>
          ))}
        </div>
      )}

      <Pagination count={filtered.length} page={page} pageSize={PAGE_SIZE} onPage={setPage} />
    </div>
  );
}
