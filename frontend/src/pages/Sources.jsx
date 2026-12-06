import { AlertTriangle, CheckCircle2, RefreshCw, XCircle } from "lucide-react";
import { useCallback, useEffect, useState } from "react";
import { api, formatDateTime, timeAgo } from "../api/client";
import { useApiError } from "../hooks";

const COLLECTABLE = ["Authorized", "Public access permitted"];

const PERMISSION_STYLE = {
  Authorized: "bg-green-100 text-green-800",
  "Public access permitted": "bg-sky-100 text-sky-800",
  "Permission required": "bg-amber-100 text-amber-800",
  Prohibited: "bg-red-100 text-red-800",
  Unknown: "bg-stone-100 text-stone-600",
};

export default function Sources() {
  const [sources, setSources] = useState([]);
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState({});
  const [notice, setNotice] = useState("");
  const { error, showError, setError } = useApiError();

  const load = useCallback(async () => {
    setLoading(true);
    try {
      const data = await api.getSources();
      setSources(data.results || []);
    } catch (err) {
      showError(err);
    } finally {
      setLoading(false);
    }
  }, [showError]);

  useEffect(() => {
    load();
  }, [load]);

  const setBusyFor = (id, value) =>
    setBusy((prev) => ({ ...prev, [id]: value }));

  const sync = async (source) => {
    setError("");
    setNotice("");
    setBusyFor(source.id, "sync");
    try {
      const log = await api.syncSource(source.id);
      setNotice(
        `Sync finished for ${source.source_name}: ${log.jobs_found ?? 0} found, ${log.jobs_added ?? 0} added, ${log.duplicates_found ?? 0} duplicates.`,
      );
      load();
    } catch (err) {
      showError(err);
    } finally {
      setBusyFor(source.id, "");
    }
  };

  const toggle = async (source) => {
    setError("");
    setNotice("");
    setBusyFor(source.id, "toggle");
    try {
      const updated = await api.toggleSource(source.id);
      setSources((prev) => prev.map((s) => (s.id === source.id ? updated : s)));
      setNotice(`${source.source_name} is now ${updated.is_enabled ? "enabled" : "disabled"}.`);
    } catch (err) {
      showError(err);
    } finally {
      setBusyFor(source.id, "");
    }
  };

  return (
    <div className="space-y-5">
      <div>
        <h1 className="text-2xl font-bold text-stone-900">Source Management</h1>
        <p className="mt-1 text-sm text-stone-500">
          Where jobs come from, what is permitted, and when each source last
          synced. Only Authorized or Public-access sources can be enabled —
          prohibited sources can never be collected.
        </p>
      </div>

      {notice && (
        <div className="flex items-start gap-2 rounded-md border border-green-200 bg-green-50 px-4 py-3 text-sm text-green-800">
          <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0" /> {notice}
        </div>
      )}
      {error && (
        <div className="flex items-start gap-2 rounded-md border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-800">
          <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0" /> {error}
        </div>
      )}

      {loading ? (
        <p className="text-sm text-stone-500">Loading sources…</p>
      ) : sources.length === 0 ? (
        <p className="rounded-lg border border-dashed border-stone-300 bg-white p-6 text-sm text-stone-500">
          No sources configured yet. Add them in the Django admin.
        </p>
      ) : (
        <div className="grid gap-3">
          {sources.map((source) => {
            const canCollect = COLLECTABLE.includes(source.permission_status);
            const syncing = busy[source.id] === "sync";
            const toggling = busy[source.id] === "toggle";
            return (
              <article key={source.id} className="rounded-lg border border-stone-200 bg-white p-5 shadow-sm">
                <div className="flex flex-wrap items-start justify-between gap-3">
                  <div>
                    <h2 className="text-base font-semibold text-stone-900">{source.source_name}</h2>
                    <p className="mt-0.5 text-sm text-stone-500">{source.base_url}</p>
                    <p className="mt-1 text-xs text-stone-500">
                      {source.source_type} · {source.collection_method || "No method recorded"} · every {source.collection_interval} min
                    </p>
                  </div>
                  <span className={`rounded-full px-2.5 py-1 text-xs font-medium ${PERMISSION_STYLE[source.permission_status] || "bg-stone-100 text-stone-600"}`}>
                    {source.permission_status}
                  </span>
                </div>

                <dl className="mt-4 grid gap-x-6 gap-y-2 text-sm sm:grid-cols-2 lg:grid-cols-4">
                  <div>
                    <dt className="text-stone-500">Last checked</dt>
                    <dd className="font-medium text-stone-900">{source.last_checked_at ? timeAgo(source.last_checked_at) : "Never"}</dd>
                  </div>
                  <div>
                    <dt className="text-stone-500">Last successful sync</dt>
                    <dd className="font-medium text-stone-900">
                      {source.last_successful_sync ? formatDateTime(source.last_successful_sync) : "Never"}
                    </dd>
                  </div>
                  <div>
                    <dt className="text-stone-500">Next scheduled sync</dt>
                    <dd className="font-medium text-stone-900">
                      {source.next_scheduled_sync ? formatDateTime(source.next_scheduled_sync) : "Not scheduled"}
                    </dd>
                  </div>
                  <div>
                    <dt className="text-stone-500">Collected</dt>
                    <dd className="font-medium text-stone-900">
                      {source.total_jobs_found} found · {source.total_jobs_added} added
                    </dd>
                  </div>
                </dl>

                {source.last_error && (
                  <p className="mt-3 flex items-start gap-1.5 rounded-md bg-red-50 px-3 py-2 text-xs text-red-800">
                    <XCircle className="mt-0.5 h-3.5 w-3.5 shrink-0" /> Last error: {source.last_error}
                  </p>
                )}

                <div className="mt-4 flex flex-wrap items-center gap-2 border-t border-stone-100 pt-3">
                  <button
                    type="button"
                    onClick={() => toggle(source)}
                    disabled={toggling || (!canCollect && !source.is_enabled)}
                    title={
                      canCollect
                        ? "Enable or disable automated collection for this source"
                        : "This source cannot be enabled: automated collection is not permitted"
                    }
                    className="rounded-md border border-stone-300 px-3 py-1.5 text-sm font-medium text-stone-700 hover:border-green-600 hover:text-green-700 disabled:cursor-not-allowed disabled:opacity-40"
                  >
                    {source.is_enabled ? "Disable" : "Enable"}
                  </button>
                  <button
                    type="button"
                    onClick={() => sync(source)}
                    disabled={!canCollect || !source.is_enabled || syncing}
                    title={
                      !canCollect
                        ? "Sync is not offered for this source: automated collection is not permitted"
                        : !source.is_enabled
                          ? "Enable the source before syncing"
                          : "Run a collection now"
                    }
                    className="flex items-center gap-1.5 rounded-md bg-green-600 px-3 py-1.5 text-sm font-medium text-white hover:bg-green-700 disabled:cursor-not-allowed disabled:opacity-40"
                  >
                    <RefreshCw className={`h-4 w-4 ${syncing ? "animate-spin" : ""}`} />
                    {syncing ? "Syncing…" : "Sync Now"}
                  </button>
                  {!canCollect && (
                    <span className="text-xs text-stone-500">
                      Sync is not available for this source — automated
                      collection is not permitted.
                    </span>
                  )}
                </div>
              </article>
            );
          })}
        </div>
      )}
    </div>
  );
}
