import { AlertTriangle, CheckCircle2, ChevronDown, RefreshCw, XCircle } from "lucide-react";
import { useCallback, useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { api, formatDateTime, timeAgo } from "../api/client";
import { Badge, EmptyState, ErrorBanner, Skeleton } from "../components/ui";
import { useToast } from "../context/ToastContext";
import { useApiError } from "../hooks";

const COLLECTABLE = ["Authorized", "Public access permitted"];

const PERMISSION_TONE = {
  Authorized: "green",
  "Public access permitted": "sky",
  "Permission required": "amber",
  Prohibited: "red",
  Unknown: "stone",
};

/** Operational status derived from real source fields — nothing here
    is invented: it only reads is_enabled, permission_status,
    last_error and last_successful_sync. */
function deriveStatus(source) {
  if (source.permission_status === "Prohibited")
    return { label: "Not permitted", tone: "red" };
  if (source.permission_status === "Permission required")
    return { label: "Permission required", tone: "amber" };
  if (!source.is_enabled) return { label: "Disabled", tone: "stone" };
  if (source.last_error) return { label: "Failed", tone: "red" };
  if (!source.last_successful_sync)
    return { label: "Awaiting configuration", tone: "amber" };
  return { label: "Operational", tone: "green" };
}

export default function Sources() {
  const [sources, setSources] = useState([]);
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState({});
  const [expanded, setExpanded] = useState(null);
  const [notice, setNotice] = useState("");
  const [syncAllState, setSyncAllState] = useState(null);
  const { error, showError, setError } = useApiError();
  const { toast } = useToast();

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

  /** Sync every enabled, collectable source in parallel. Each source
      reports its own honest state (running → done / failed); nothing
      here pretends to be live progress. */
  const syncAll = async () => {
    const targets = sources.filter(
      (s) => s.is_enabled && COLLECTABLE.includes(s.permission_status),
    );
    if (targets.length === 0) {
      toast("No enabled sources to sync.", "info");
      return;
    }
    setError("");
    setSyncAllState({ running: true, results: {} });
    const mark = (id, state) =>
      setSyncAllState((prev) =>
        prev ? { ...prev, results: { ...prev.results, [id]: state } } : prev,
      );
    const outcomes = await Promise.allSettled(
      targets.map(async (source) => {
        mark(source.id, "running");
        try {
          await api.syncSource(source.id);
          mark(source.id, "done");
          return "done";
        } catch {
          mark(source.id, "failed");
          return "failed";
        }
      }),
    );
    const done = outcomes.filter((o) => o.value === "done").length;
    const failed = outcomes.length - done;
    setSyncAllState((prev) => (prev ? { ...prev, running: false } : prev));
    setNotice(`Sync all finished: ${done} source${done === 1 ? "" : "s"} synced${failed ? `, ${failed} failed` : ""}.`);
    toast(
      failed
        ? `Sync all finished — ${done} synced, ${failed} failed. Check the logs.`
        : `Sync all finished — ${done} source${done === 1 ? "" : "s"} synced.`,
      failed ? "error" : "success",
    );
    load();
  };

  const syncableCount = sources.filter(
    (s) => s.is_enabled && COLLECTABLE.includes(s.permission_status),
  ).length;

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold tracking-tight text-ink">Source Management</h1>
          <p className="mt-1 text-sm text-muted">
            Where jobs come from, what is permitted, and when each source last
            synced. Only Authorized or Public-access sources can be enabled —
            prohibited sources can never be collected.
          </p>
        </div>
        <button
          type="button"
          onClick={syncAll}
          disabled={syncAllState?.running || syncableCount === 0}
          className="flex items-center gap-1.5 rounded-lg bg-emerald-600 px-4 py-2 text-sm font-medium text-white transition-colors hover:bg-emerald-700 disabled:cursor-not-allowed disabled:opacity-40"
        >
          <RefreshCw className={`h-4 w-4 ${syncAllState?.running ? "animate-spin" : ""}`} />
          {syncAllState?.running ? "Syncing all…" : `Sync all (${syncableCount})`}
        </button>
      </div>

      {notice && (
        <div className="flex items-start gap-2 rounded-lg border border-success/30 bg-success-soft px-4 py-3 text-sm text-success">
          <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0" /> {notice}
        </div>
      )}
      {error && <ErrorBanner message={error} />}

      {loading ? (
        <div className="grid gap-3">
          <Skeleton className="h-44" />
          <Skeleton className="h-44" />
        </div>
      ) : sources.length === 0 ? (
        <EmptyState
          title="No sources configured yet"
          body="Add them in the Django admin."
        />
      ) : (
        <div className="grid gap-3">
          {sources.map((source) => {
            const canCollect = COLLECTABLE.includes(source.permission_status);
            const syncing = busy[source.id] === "sync";
            const toggling = busy[source.id] === "toggle";
            const status = deriveStatus(source);
            const allState = syncAllState?.results[source.id];
            const isOpen = expanded === source.id;
            return (
              <article key={source.id} className="rounded-xl border border-line bg-surface p-5 shadow-sm transition-shadow hover:shadow-md">
                <div className="flex flex-wrap items-start justify-between gap-3">
                  <div className="min-w-0">
                    <div className="flex flex-wrap items-center gap-2">
                      <h2 className="text-base font-semibold text-ink">{source.source_name}</h2>
                      <Badge tone={status.tone}>{status.label}</Badge>
                      <Badge tone={PERMISSION_TONE[source.permission_status] || "stone"}>
                        {source.permission_status}
                      </Badge>
                    </div>
                    <p className="mt-0.5 truncate text-sm text-muted">
                      <a href={source.base_url} target="_blank" rel="noreferrer" className="hover:text-accent-ink hover:underline">
                        {source.base_url}
                      </a>
                    </p>
                    <p className="mt-1 text-xs text-muted">
                      {source.source_type} · {source.collection_method || "No method recorded"} · every {source.collection_interval} min
                    </p>
                  </div>
                  <div className="flex items-center gap-2">
                    {allState === "running" && (
                      <span className="flex items-center gap-1.5 text-xs font-medium text-accent-ink">
                        <RefreshCw className="h-3.5 w-3.5 animate-spin" /> Syncing…
                      </span>
                    )}
                    {allState === "done" && (
                      <span className="text-xs font-medium text-success">Synced ✓</span>
                    )}
                    {allState === "failed" && (
                      <span className="text-xs font-medium text-danger">Sync failed</span>
                    )}
                    <button
                      type="button"
                      onClick={() => setExpanded(isOpen ? null : source.id)}
                      aria-expanded={isOpen}
                      className="flex items-center gap-1 rounded-lg border border-line px-2.5 py-1.5 text-xs font-medium text-ink-2 transition-colors hover:border-accent hover:text-accent-ink"
                    >
                      Details
                      <ChevronDown className={`h-3.5 w-3.5 transition-transform ${isOpen ? "rotate-180" : ""}`} />
                    </button>
                  </div>
                </div>

                <dl className="mt-4 grid gap-x-6 gap-y-2 text-sm sm:grid-cols-2 lg:grid-cols-4">
                  <div>
                    <dt className="text-muted">Last checked</dt>
                    <dd className="font-medium text-ink">{source.last_checked_at ? timeAgo(source.last_checked_at) : "Never"}</dd>
                  </div>
                  <div>
                    <dt className="text-muted">Last successful sync</dt>
                    <dd className="font-medium text-ink">
                      {source.last_successful_sync ? formatDateTime(source.last_successful_sync) : "Never"}
                    </dd>
                  </div>
                  <div>
                    <dt className="text-muted">Next scheduled sync</dt>
                    <dd className="font-medium text-ink">
                      {source.next_scheduled_sync ? formatDateTime(source.next_scheduled_sync) : "Not scheduled"}
                    </dd>
                  </div>
                  <div>
                    <dt className="text-muted">Collected</dt>
                    <dd className="font-medium text-ink">
                      {source.total_jobs_found} found · {source.total_jobs_added} added
                    </dd>
                  </div>
                </dl>

                {isOpen && (
                  <dl className="anim-fade mt-4 grid gap-x-6 gap-y-2 border-t border-line pt-4 text-sm sm:grid-cols-2 lg:grid-cols-4">
                    <div>
                      <dt className="text-muted">Collection method</dt>
                      <dd className="font-medium text-ink">{source.collection_method || "—"}</dd>
                    </div>
                    <div>
                      <dt className="text-muted">Collection interval</dt>
                      <dd className="font-medium text-ink">Every {source.collection_interval} minutes</dd>
                    </div>
                    <div>
                      <dt className="text-muted">Currently syncing</dt>
                      <dd className="font-medium text-ink">{source.is_syncing ? "Yes" : "No"}</dd>
                    </div>
                    <div>
                      <dt className="text-muted">Enabled</dt>
                      <dd className="font-medium text-ink">{source.is_enabled ? "Yes" : "No"}</dd>
                    </div>
                  </dl>
                )}

                {source.last_error && (
                  <p className="mt-3 flex items-start gap-1.5 rounded-lg bg-danger-soft px-3 py-2 text-xs text-danger">
                    <XCircle className="mt-0.5 h-3.5 w-3.5 shrink-0" /> Last error: {source.last_error}
                  </p>
                )}

                <div className="mt-4 flex flex-wrap items-center gap-2 border-t border-line pt-3">
                  <button
                    type="button"
                    onClick={() => toggle(source)}
                    disabled={toggling || (!canCollect && !source.is_enabled)}
                    title={
                      canCollect
                        ? "Enable or disable automated collection for this source"
                        : "This source cannot be enabled: automated collection is not permitted"
                    }
                    className="rounded-lg border border-line px-3 py-1.5 text-sm font-medium text-ink-2 transition-colors hover:border-accent hover:text-accent-ink disabled:cursor-not-allowed disabled:opacity-40"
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
                    className="flex items-center gap-1.5 rounded-lg bg-emerald-600 px-3 py-1.5 text-sm font-medium text-white transition-colors hover:bg-emerald-700 disabled:cursor-not-allowed disabled:opacity-40"
                  >
                    <RefreshCw className={`h-4 w-4 ${syncing ? "animate-spin" : ""}`} />
                    {syncing ? "Syncing…" : "Sync Now"}
                  </button>
                  <Link
                    to={`/logs?source=${source.id}`}
                    className="rounded-lg border border-line px-3 py-1.5 text-sm font-medium text-ink-2 transition-colors hover:border-accent hover:text-accent-ink"
                  >
                    View history
                  </Link>
                  {!canCollect && (
                    <span className="text-xs text-muted">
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
