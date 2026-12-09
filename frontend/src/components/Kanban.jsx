import { GripVertical } from "lucide-react";
import { useState } from "react";
import { Link } from "react-router-dom";
import { formatDate } from "../api/client";

// Column border tone per application status. Presentation only:
// the keys must match backend jobs.models.ApplicationStatus values
// (the status list itself comes from GET /api/meta/ via the
// Applications page, which passes it in as `statuses`).
const COLUMN_TONE = {
  Interested: "border-line",
  Shortlisted: "border-sky-300 dark:border-sky-800",
  Applied: "border-amber-300 dark:border-amber-800",
  Interview: "border-violet-300 dark:border-violet-800",
  Rejected: "border-red-300 dark:border-red-800",
  Selected: "border-emerald-400 dark:border-emerald-700",
};

/** Kanban board for the application tracker. Cards drag between the six
    status columns (HTML5 drag-and-drop); dropping calls onStatusChange,
    which PATCHes the row — the database stays the source of truth. A
    status select on every card is the accessible fallback. */
export default function Kanban({ rows, statuses, onStatusChange, onDelete }) {
  const [dragId, setDragId] = useState(null);
  const [overCol, setOverCol] = useState(null);

  const drop = (status) => {
    if (dragId == null) return;
    const row = rows.find((r) => r.id === dragId);
    if (row && row.application_status !== status) onStatusChange(row.id, status);
    setDragId(null);
    setOverCol(null);
  };

  return (
    <div className="flex gap-3 overflow-x-auto pb-2">
      {statuses.map((status) => {
        const cards = rows.filter((r) => r.application_status === status);
        return (
          <section
            key={status}
            aria-label={`${status} column`}
            onDragOver={(e) => {
              e.preventDefault();
              setOverCol(status);
            }}
            onDragLeave={() => setOverCol((c) => (c === status ? null : c))}
            onDrop={(e) => {
              e.preventDefault();
              drop(status);
            }}
            className={`w-64 shrink-0 rounded-xl border bg-surface-2/60 p-2.5 transition-colors ${
              overCol === status ? "border-accent bg-accent-soft/50" : COLUMN_TONE[status] || "border-line"
            }`}
          >
            <header className="flex items-center justify-between px-1.5 pb-2 pt-1">
              <h3 className="text-sm font-semibold text-ink">{status}</h3>
              <span className="rounded-full bg-surface px-2 py-0.5 text-xs font-medium text-muted">
                {cards.length}
              </span>
            </header>
            <div className="space-y-2">
              {cards.length === 0 && (
                <p className="rounded-lg border border-dashed border-line px-3 py-4 text-center text-xs text-muted">
                  Drop cards here
                </p>
              )}
              {cards.map((row) => (
                <article
                  key={row.id}
                  draggable
                  onDragStart={(e) => {
                    e.dataTransfer.setData("text/plain", String(row.id));
                    setDragId(row.id);
                  }}
                  onDragEnd={() => {
                    setDragId(null);
                    setOverCol(null);
                  }}
                  className={`cursor-grab rounded-lg border border-line bg-surface p-3 shadow-sm transition-all hover:shadow-md active:cursor-grabbing ${
                    dragId === row.id ? "opacity-40" : ""
                  }`}
                >
                  <div className="flex items-start justify-between gap-2">
                    <Link
                      to={`/jobs/${row.job.id}`}
                      className="min-w-0 text-sm font-semibold leading-snug text-ink hover:text-accent-ink"
                    >
                      {row.job.title}
                    </Link>
                    <GripVertical className="h-4 w-4 shrink-0 text-muted" />
                  </div>
                  <p className="mt-0.5 truncate text-xs text-muted">
                    {row.job.company_name} · {row.job.location || "—"}
                  </p>
                  {row.applied_date && (
                    <p className="mt-1 text-xs text-muted">
                      Applied {formatDate(row.applied_date)}
                    </p>
                  )}
                  {row.notes && (
                    <p className="mt-1.5 line-clamp-2 text-xs leading-relaxed text-ink-2">
                      {row.notes}
                    </p>
                  )}
                  <div className="mt-2.5 flex items-center gap-2">
                    <select
                      value={row.application_status}
                      onChange={(e) => onStatusChange(row.id, e.target.value)}
                      aria-label={`Move ${row.job.title} to status`}
                      className="w-full rounded-md border border-line bg-surface px-1.5 py-1 text-xs text-ink outline-none focus:border-accent"
                    >
                      {statuses.map((s) => (
                        <option key={s} value={s}>
                          {s}
                        </option>
                      ))}
                    </select>
                    <button
                      type="button"
                      onClick={() => onDelete(row.id)}
                      aria-label={`Delete ${row.job.title} from tracker`}
                      className="shrink-0 rounded-md px-1.5 py-1 text-xs font-medium text-danger hover:bg-danger-soft"
                    >
                      Delete
                    </button>
                  </div>
                </article>
              ))}
            </div>
          </section>
        );
      })}
    </div>
  );
}
