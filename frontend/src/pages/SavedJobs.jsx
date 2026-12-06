import { Trash2 } from "lucide-react";
import { useCallback, useEffect, useState } from "react";
import { api, formatDate } from "../api/client";
import JobCard from "../components/JobCard";
import { useApiError } from "../hooks";

export default function SavedJobs() {
  const [rows, setRows] = useState([]);
  const [loading, setLoading] = useState(true);
  const { error, showError } = useApiError();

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
  }, [load]);

  const remove = async (row) => {
    try {
      await api.deleteBookmark(row.id);
      setRows((prev) => prev.filter((r) => r.id !== row.id));
    } catch (err) {
      showError(err);
    }
  };

  return (
    <div className="space-y-5">
      <div>
        <h1 className="text-2xl font-bold text-stone-900">Saved Jobs</h1>
        <p className="mt-1 text-sm text-stone-500">
          Jobs you bookmarked. Removing one here only removes the bookmark —
          the listing stays in the database.
        </p>
      </div>

      {error && (
        <div className="rounded-md border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-800">
          {error}
        </div>
      )}

      {loading ? (
        <p className="text-sm text-stone-500">Loading saved jobs…</p>
      ) : rows.length === 0 ? (
        <p className="rounded-lg border border-dashed border-stone-300 bg-white p-6 text-sm text-stone-500">
          No saved jobs yet. Use the bookmark button on any job card to save
          it here.
        </p>
      ) : (
        <div className="grid gap-3">
          {rows.map((row) => (
            <div key={row.id} className="relative">
              <JobCard job={row.job} saved onToggleSave={() => remove(row)} />
              <div className="flex items-center justify-between rounded-b-lg border border-t-0 border-stone-200 bg-stone-50 px-5 py-2 text-xs text-stone-500">
                <span>
                  Saved {formatDate(row.saved_at)}
                  {row.notes ? ` — ${row.notes}` : ""}
                </span>
                <button
                  type="button"
                  onClick={() => remove(row)}
                  className="flex items-center gap-1 font-medium text-red-700 hover:underline"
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
