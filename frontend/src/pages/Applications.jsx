import { Trash2 } from "lucide-react";
import { useCallback, useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { api } from "../api/client";
import { useApiError } from "../hooks";

const STATUSES = ["Interested", "Shortlisted", "Applied", "Interview", "Rejected", "Selected"];

const STATUS_STYLE = {
  Interested: "bg-stone-100 text-stone-700",
  Shortlisted: "bg-sky-100 text-sky-800",
  Applied: "bg-amber-100 text-amber-800",
  Interview: "bg-violet-100 text-violet-800",
  Rejected: "bg-red-100 text-red-800",
  Selected: "bg-green-100 text-green-800",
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
  const { error, showError, setError } = useApiError();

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
  }, [load]);

  const patchRow = async (id, patch) => {
    try {
      const updated = await api.updateApplication(id, patch);
      setRows((prev) => prev.map((r) => (r.id === id ? updated : r)));
    } catch (err) {
      showError(err);
    }
  };

  const saveDraft = async (id) => {
    const d = drafts[id] || {};
    await patchRow(id, {
      notes: d.notes,
      applied_date: d.applied_date || null,
      interview_date: d.interview_date ? new Date(d.interview_date).toISOString() : null,
    });
  };

  const remove = async (id) => {
    try {
      await api.deleteApplication(id);
      setRows((prev) => prev.filter((r) => r.id !== id));
    } catch (err) {
      showError(err);
    }
  };

  return (
    <div className="space-y-5">
      <div>
        <h1 className="text-2xl font-bold text-stone-900">Application Tracker</h1>
        <p className="mt-1 text-sm text-stone-500">
          Track where each application stands. Changes save to the backend —
          deleting a row here never deletes the job itself.
        </p>
      </div>

      {error && (
        <div className="rounded-md border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-800">
          {error}
        </div>
      )}

      {loading ? (
        <p className="text-sm text-stone-500">Loading applications…</p>
      ) : rows.length === 0 ? (
        <p className="rounded-lg border border-dashed border-stone-300 bg-white p-6 text-sm text-stone-500">
          Nothing tracked yet. Open a job and click “Track this application”,
          or save jobs first and track them from there.
        </p>
      ) : (
        <div className="grid gap-3">
          {rows.map((row) => {
            const d = drafts[row.id] || {};
            return (
              <article key={row.id} className="rounded-lg border border-stone-200 bg-white p-5 shadow-sm">
                <div className="flex flex-wrap items-start justify-between gap-3">
                  <div className="min-w-0">
                    <Link to={`/jobs/${row.job.id}`} className="text-base font-semibold text-stone-900 hover:text-green-700">
                      {row.job.title}
                    </Link>
                    <p className="mt-0.5 text-sm text-stone-600">
                      {row.job.company_name} · {row.job.location || "Location not specified"}
                    </p>
                  </div>
                  <div className="flex items-center gap-2">
                    <span className={`rounded-full px-2.5 py-1 text-xs font-medium ${STATUS_STYLE[row.application_status] || "bg-stone-100 text-stone-700"}`}>
                      {row.application_status}
                    </span>
                    <button
                      type="button"
                      onClick={() => remove(row.id)}
                      title="Delete this tracked application"
                      className="rounded-md border border-stone-200 p-2 text-stone-500 hover:border-red-300 hover:text-red-700"
                    >
                      <Trash2 className="h-4 w-4" />
                    </button>
                  </div>
                </div>

                <div className="mt-4 grid gap-3 sm:grid-cols-3">
                  <label className="block">
                    <span className="mb-1 block text-xs font-medium text-stone-500">Status</span>
                    <select
                      value={row.application_status}
                      onChange={(e) => patchRow(row.id, { application_status: e.target.value })}
                      className="w-full rounded-md border border-stone-300 bg-white px-2 py-2 text-sm"
                    >
                      {STATUSES.map((s) => (
                        <option key={s} value={s}>{s}</option>
                      ))}
                    </select>
                  </label>
                  <label className="block">
                    <span className="mb-1 block text-xs font-medium text-stone-500">Applied date</span>
                    <input
                      type="date"
                      value={d.applied_date || ""}
                      onChange={(e) => setDrafts((prev) => ({ ...prev, [row.id]: { ...prev[row.id], applied_date: e.target.value } }))}
                      className="w-full rounded-md border border-stone-300 bg-white px-2 py-2 text-sm"
                    />
                  </label>
                  <label className="block">
                    <span className="mb-1 block text-xs font-medium text-stone-500">Interview date &amp; time</span>
                    <input
                      type="datetime-local"
                      value={d.interview_date || ""}
                      onChange={(e) => setDrafts((prev) => ({ ...prev, [row.id]: { ...prev[row.id], interview_date: e.target.value } }))}
                      className="w-full rounded-md border border-stone-300 bg-white px-2 py-2 text-sm"
                    />
                  </label>
                </div>

                <label className="mt-3 block">
                  <span className="mb-1 block text-xs font-medium text-stone-500">Notes</span>
                  <textarea
                    value={d.notes || ""}
                    onChange={(e) => setDrafts((prev) => ({ ...prev, [row.id]: { ...prev[row.id], notes: e.target.value } }))}
                    rows={2}
                    placeholder="Cover letter sent, contact name, follow-up…"
                    className="w-full rounded-md border border-stone-300 bg-white px-3 py-2 text-sm outline-none focus:border-green-600"
                  />
                </label>

                <div className="mt-3 flex justify-end">
                  <button
                    type="button"
                    onClick={() => saveDraft(row.id)}
                    className="rounded-md bg-green-600 px-4 py-2 text-sm font-medium text-white hover:bg-green-700"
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
