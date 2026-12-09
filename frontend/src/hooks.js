import { useCallback, useEffect, useRef, useState } from "react";
import { api } from "./api/client";

/** Debounce a value (search input): updates only after `delay` ms of quiet. */
export function useDebounce(value, delay = 300) {
  const [debounced, setDebounced] = useState(value);
  useEffect(() => {
    const t = window.setTimeout(() => setDebounced(value), delay);
    return () => window.clearTimeout(t);
  }, [value, delay]);
  return debounced;
}

/** Animated count-up for stat numbers. Instant when the user prefers
    reduced motion. Returns the currently displayed (rounded) value. */
export function useAnimatedNumber(value) {
  const [display, setDisplay] = useState(0);
  const prevRef = useRef(0);
  useEffect(() => {
    const target = Number(value) || 0;
    const from = prevRef.current;
    prevRef.current = target;
    const reducedMotion =
      typeof window.matchMedia === "function" &&
      window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    if (reducedMotion || from === target) {
      setDisplay(target);
      return;
    }
    const start = performance.now();
    const duration = 600;
    let raf;
    const step = (now) => {
      const p = Math.min(1, (now - start) / duration);
      const eased = 1 - (1 - p) * (1 - p);
      setDisplay(Math.round(from + (target - from) * eased));
      if (p < 1) raf = requestAnimationFrame(step);
    };
    raf = requestAnimationFrame(step);
    return () => cancelAnimationFrame(raf);
  }, [value]);
  return display;
}

/** All jobs (for dashboard charts), fetched once per mount. */
export function useAllJobs() {
  const [jobs, setJobs] = useState([]);
  const [loading, setLoading] = useState(true);
  useEffect(() => {
    let alive = true;
    api
      .fetchAllJobs()
      .then((list) => alive && setJobs(list))
      .catch(() => alive && setJobs([]))
      .finally(() => alive && setLoading(false));
    return () => {
      alive = false;
    };
  }, []);
  return { jobs, loading };
}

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
