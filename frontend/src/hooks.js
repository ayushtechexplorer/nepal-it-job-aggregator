import { useCallback, useEffect, useState } from "react";
import { api } from "./api/client";

/** Bookmark state shared by the job lists: jobId -> bookmark row id. */
export function useBookmarks() {
  const [savedMap, setSavedMap] = useState(new Map());
  const [loading, setLoading] = useState(true);

  const refresh = useCallback(async () => {
    try {
      const data = await api.getBookmarks({ page_size: 100 });
      const map = new Map();
      (data.results || []).forEach((row) => {
        if (row.job) map.set(row.job.id, row.id);
      });
      setSavedMap(map);
    } catch {
      // Bookmarks are a convenience; a failed load must not break the list.
      setSavedMap(new Map());
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    refresh();
  }, [refresh]);

  const toggleSave = useCallback(
    async (job) => {
      const existing = savedMap.get(job.id);
      if (existing) {
        await api.deleteBookmark(existing);
        setSavedMap((prev) => {
          const next = new Map(prev);
          next.delete(job.id);
          return next;
        });
      } else {
        const row = await api.addBookmark(job.id);
        setSavedMap((prev) => new Map(prev).set(job.id, row.id));
      }
    },
    [savedMap],
  );

  return { savedMap, loading, toggleSave, refresh };
}

export function useApiError() {
  const [error, setError] = useState("");
  const showError = useCallback((err) => {
    const detail =
      err?.response?.data?.detail ||
      err?.response?.data?.job_id?.[0] ||
      err?.message ||
      "Something went wrong.";
    setError(typeof detail === "string" ? detail : "Something went wrong.");
  }, []);
  return { error, setError, showError };
}
