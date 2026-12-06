import { useCallback, useEffect, useState } from "react";
import { api, formatDateTime } from "../api/client";
import Pagination from "../components/Pagination";
import { useApiError } from "../hooks";

const STATUS_STYLE = {
  success: "bg-green-100 text-green-800",
  partial: "bg-amber-100 text-amber-800",
  failed: "bg-red-100 text-red-800",
  blocked: "bg-red-100 text-red-800",
  skipped: "bg-stone-100 text-stone-600",
};

export default function ScraperLogs() {
  const [logs, setLogs] = useState([]);
  const [count, setCount] = useState(0);
  const [page, setPage] = useState(1);
  const [sources, setSources] = useState([]);
  const [sourceFilter, setSourceFilter] = useState("");
  const [loading, setLoading] = useState(true);
  const { error, showError } = useApiError();

  useEffect(() => {
    api.getSources().then((data) => setSources(data.results || [])).catch(() => {});
  }, []);

  const load = useCallback(async () => {
    setLoading(true);
    try {
      const params = { page };
      if (sourceFilter) params.source = sourceFilter;
      const data = await api.getLogs(params);
      setLogs(data.results || []);
      setCount(data.count || 0);
    } catch (err) {
      showError(err);
    } finally {
      setLoading(false);
    }
  }, [page, sourceFilter, showError]);

  useEffect(() => {
    load();
  }, [load]);

  return (
    <div className="space-y-5">
      <div>
        <h1 className="text-2xl font-bold text-stone-900">Scraper Logs</h1>
        <p className="mt-1 text-sm text-stone-500">
          Every collection attempt, newest first — what was found, what was
          added, what was skipped as a duplicate, and what failed.
        </p>
      </div>

      {error && (
        <div className="rounded-md border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-800">
          {error}
        </div>
      )}

      <div className="flex flex-wrap items-center gap-2">
        <label className="flex items-center gap-2 text-sm text-stone-600">
          Source
          <select
            value={sourceFilter}
            onChange={(e) => {
              setSourceFilter(e.target.value);
              setPage(1);
            }}
            className="rounded-md border border-stone-300 bg-white px-2 py-1.5 text-sm"
          >
            <option value="">All sources</option>
            {sources.map((s) => (
              <option key={s.id} value={s.id}>{s.source_name}</option>
            ))}
          </select>
        </label>
        <button
          type="button"
          onClick={load}
          className="rounded-md border border-stone-300 bg-white px-3 py-1.5 text-sm font-medium text-stone-700 hover:border-green-600 hover:text-green-700"
        >
          Refresh
        </button>
      </div>

      {loading ? (
        <p className="text-sm text-stone-500">Loading logs…</p>
      ) : logs.length === 0 ? (
        <p className="rounded-lg border border-dashed border-stone-300 bg-white p-6 text-sm text-stone-500">
          No collection runs logged yet. Run a sync from the Sources page.
        </p>
      ) : (
        <div className="overflow-x-auto rounded-lg border border-stone-200 bg-white shadow-sm">
          <table className="w-full min-w-[720px] text-left text-sm">
            <thead className="border-b border-stone-200 bg-stone-50 text-xs uppercase tracking-wide text-stone-500">
              <tr>
                <th className="px-4 py-3 font-medium">Started</th>
                <th className="px-4 py-3 font-medium">Source</th>
                <th className="px-4 py-3 font-medium">Status</th>
                <th className="px-4 py-3 font-medium">Found</th>
                <th className="px-4 py-3 font-medium">Added</th>
                <th className="px-4 py-3 font-medium">Duplicates</th>
                <th className="px-4 py-3 font-medium">Errors</th>
                <th className="px-4 py-3 font-medium">Duration</th>
              </tr>
            </thead>
            <tbody>
              {logs.map((log) => (
                <tr key={log.id} className="border-b border-stone-100 last:border-0">
                  <td className="px-4 py-3 text-stone-700">{formatDateTime(log.start_time)}</td>
                  <td className="px-4 py-3 font-medium text-stone-900">
                    {sources.find((s) => s.id === log.source)?.source_name || `Source #${log.source}`}
                  </td>
                  <td className="px-4 py-3">
                    <span className={`rounded-full px-2 py-0.5 text-xs font-medium ${STATUS_STYLE[log.status] || "bg-stone-100 text-stone-600"}`}>
                      {log.status}
                    </span>
                    {log.error_message && (
                      <p className="mt-1 max-w-xs text-xs text-red-700">{log.error_message}</p>
                    )}
                  </td>
                  <td className="px-4 py-3 text-stone-700">{log.jobs_found}</td>
                  <td className="px-4 py-3 text-stone-700">{log.jobs_added}</td>
                  <td className="px-4 py-3 text-stone-700">{log.duplicates_found}</td>
                  <td className="px-4 py-3 text-stone-700">{log.errors}</td>
                  <td className="px-4 py-3 text-stone-700">
                    {log.duration_seconds != null ? `${log.duration_seconds}s` : "—"}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}

      <Pagination count={count} page={page} pageSize={20} onPage={setPage} />
    </div>
  );
}
