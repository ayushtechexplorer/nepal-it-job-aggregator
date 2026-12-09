import { KanbanSquare, LayoutList, Trash2 } from "lucide-react";
import { useCallback, useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { api } from "../api/client";
import Kanban from "../components/Kanban";
import { Badge, EmptyState, ErrorBanner, Skeleton } from "../components/ui";
import { useToast } from "../context/ToastContext";
import { useApiError } from "../hooks";

// Status -> badge tone. Presentation only: the keys must match
// backend jobs.models.ApplicationStatus values. The status LIST
// itself comes from GET /api/meta/ (see `statuses` below), never a
// hardcoded copy — Kanban takes it as a prop for the same reason.
const STATUS_TONE = {
  Interested: "stone",
  Shortlisted: "sky",
  Applied: "amber",
  Interview: "violet",
  Rejected: "red",
  Selected: "green",
};

function toDateInput(value) {
  if (!value) return "";
  return String(value).slice(0, 10);
}

function toDateTimeInput(value) {
  if (!value) return "";
  const d = new Date(value);
  if (Number.isNaN(d.getTime())) return "";
  const pad = (n) => String(n).padStart(2, "0");
  return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}T${pad(d.getHours())}:${pad(d.getMinutes())}`;
}

export default function Applications() {
  const [rows, setRows] = useState([]);
  const [loading, setLoading] = useState(true);
  const [drafts, setDrafts] = useState({});
  const [view, setView] = useState("board");
  const [meta, setMeta] = useState(null);
  // Application statuses from GET /api/meta/ (backend
  // ApplicationStatus). Until meta loads the board/list render no
  // status columns — the page fetches meta on mount, same as rows.
  const statuses = meta?.application_statuses || [];
  const { error, showError, setError } = useApiError();
  const { toast } = useToast();

  const load = useCallback(async () => {
    setLoading(true);
    try {
      const data = await api.getApplications({ page_size: 100 });
      const list = data.results || [];
      setRows(list);
      const d = {};
      list.forEach((r) => {
        d[r.id] = {
          notes: r.notes || "",
          applied_date: toDateInput(r.applied_date),
          interview_date: toDateTimeInput(r.interview_date),
        };
      });
      setDrafts(d);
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

  const patchRow = async (id, patch) => {
    try {
      const updated = await api.updateApplication(id, patch);
      setRows((prev) => prev.map((r) => (r.id === id ? updated : r)));
      return updated;
    } catch (err) {
      showError(err);
      toast("Could not save that change. Try again.", "error");
      return null;
    }
  };

  const changeStatus = async (id, status) => {
    const row = rows.find((r) => r.id === id);
    const updated = await patchRow(id, { application_status: status });
    if (updated) {
      toast(`Moved to ${status}.`, "success");
    }
    return updated;
  };

  const saveDraft = async (id) => {
    const d = drafts[id] || {};
    const updated = await patchRow(id, {
      notes: d.notes,
      applied_date: d.applied_date || null,
      interview_date: d.interview_date ? new Date(d.interview_date).toISOString() : null,
    });
    if (updated) toast("Notes and dates saved.", "success");
  };

  const remove = async (id) => {
    try {
      await api.deleteApplication(id);
      setRows((prev) => prev.filter((r) => r.id !== id));
      toast("Removed from the tracker.", "success");
    } catch (err) {
      showError(err);
    }
  };

  const inputCls =
    "w-full rounded-lg border border-line bg-surface px-2 py-2 text-sm text-ink outline-none transition-colors focus:border-accent focus:ring-2 focus:ring-accent/20";

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold tracking-tight text-ink">Application Tracker</h1>
          <p className="mt-1 text-sm text-muted">
            Track where each application stands. Changes save to the backend —
            deleting a row here never deletes the job itself.
          </p>
        </div>
        <div className="flex rounded-lg border border-line bg-surface p-0.5" role="group" aria-label="Tracker view">
          {[
            { value: "board", label: "Board", icon: KanbanSquare },
            { value: "list", label: "List", icon: LayoutList },
          ].map(({ value, label, icon: Icon }) => (
            <button
              key={value}
              type="button"
              onClick={() => setView(value)}
              aria-pressed={view === value}
              className={`flex items-center gap-1.5 rounded-md px-3 py-1.5 text-sm font-medium transition-colors ${
                view === value ? "bg-accent-soft text-accent-ink" : "text-muted hover:text-ink"
              }`}
            >
              <Icon className="h-4 w-4" />
              {label}
            </button>
          ))}
        </div>
      </div>

      {error && <ErrorBanner message={error} />}

      {loading ? (
        <div className="grid gap-3">
          <Skeleton className="h-40" />
          <Skeleton className="h-40" />
        </div>
      ) : rows.length === 0 ? (
        <EmptyState
          title="Nothing tracked yet"
          body="Open a job and click “Track this application”, or save jobs first and track them from there."
          action={
            <Link to="/search" className="rounded-lg bg-emerald-600 px-4 py-2 text-sm font-medium text-white hover:bg-emerald-700">
              Browse jobs
            </Link>
          }
        />
      ) : view === "board" ? (
        <Kanban rows={rows} statuses={statuses} onStatusChange={changeStatus} onDelete={remove} />
      ) : (
        <div className="grid gap-3">
          {rows.map((row) => {
            const d = drafts[row.id] || {};
            return (
              <article key={row.id} className="rounded-xl border border-line bg-surface p-5 shadow-sm">
                <div className="flex flex-wrap items-start justify-between gap-3">
                  <div className="min-w-0">
                    <Link to={`/jobs/${row.job.id}`} className="text-base font-semibold text-ink hover:text-accent-ink">
                      {row.job.title}
                    </Link>
                    <p className="mt-0.5 text-sm text-ink-2">
                      {row.job.company_name} · {row.job.location || "Location not specified"}
                    </p>
                  </div>
                  <div className="flex items-center gap-2">
                    <Badge tone={STATUS_TONE[row.application_status]}>
                      {row.application_status}
                    </Badge>
                    <button
                      type="button"
                      onClick={() => remove(row.id)}
                      title="Delete this tracked application"
                      className="rounded-lg border border-line p-2 text-muted hover:border-danger/50 hover:text-danger"
                    >
                      <Trash2 className="h-4 w-4" />
                    </button>
                  </div>
                </div>

                <div className="mt-4 grid gap-3 sm:grid-cols-3">
                  <label className="block">
                    <span className="mb-1 block text-xs font-medium text-muted">Status</span>
                    <select
                      value={row.application_status}
                      onChange={(e) => changeStatus(row.id, e.target.value)}
                      className={inputCls}
                    >
                      {statuses.map((s) => (
                        <option key={s} value={s}>{s}</option>
                      ))}
                    </select>
                  </label>
                  <label className="block">
                    <span className="mb-1 block text-xs font-medium text-muted">Applied date</span>
                    <input
                      type="date"
                      value={d.applied_date || ""}
                      onChange={(e) => setDrafts((prev) => ({ ...prev, [row.id]: { ...prev[row.id], applied_date: e.target.value } }))}
                      className={inputCls}
                    />
                  </label>
                  <label className="block">
                    <span className="mb-1 block text-xs font-medium text-muted">Interview date &amp; time</span>
                    <input
                      type="datetime-local"
                      value={d.interview_date || ""}
                      onChange={(e) => setDrafts((prev) => ({ ...prev, [row.id]: { ...prev[row.id], interview_date: e.target.value } }))}
                      className={inputCls}
                    />
                  </label>
                </div>

                <label className="mt-3 block">
                  <span className="mb-1 block text-xs font-medium text-muted">Notes</span>
                  <textarea
                    value={d.notes || ""}
                    onChange={(e) => setDrafts((prev) => ({ ...prev, [row.id]: { ...prev[row.id], notes: e.target.value } }))}
                    rows={2}
                    placeholder="Cover letter sent, contact name, follow-up…"
                    className={inputCls}
                  />
                </label>

                <div className="mt-3 flex justify-end">
                  <button
                    type="button"
                    onClick={() => saveDraft(row.id)}
                    className="rounded-lg bg-emerald-600 px-4 py-2 text-sm font-medium text-white transition-colors hover:bg-emerald-700"
                  >
                    Save notes &amp; dates
                  </button>
                </div>
              </article>
            );
          })}
        </div>
      )}
    </div>
  );
}
