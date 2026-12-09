import axios from "axios";

// In development the Vite proxy forwards /api to Django on :8000.
// For a built app pointed at a real backend, set VITE_API_URL.
const client = axios.create({
  baseURL: import.meta.env.VITE_API_URL || "/api",
  timeout: 30000,
});

function unwrap(promise) {
  return promise.then((res) => res.data);
}

// GET /api/meta/ is fetched once per page load and shared by every
// filter dropdown (categories, locations, Nepali sources, …). The
// promise is cached so parallel callers share the one request; a
// failed fetch clears the cache so the next caller retries.
let metaPromise = null;

export const api = {
  getMeta: () => {
    if (!metaPromise) {
      metaPromise = unwrap(client.get("/meta/")).catch((err) => {
        metaPromise = null;
        throw err;
      });
    }
    return metaPromise;
  },

  getStats: () => unwrap(client.get("/dashboard/statistics/")),

  listJobs: (params = {}) => unwrap(client.get("/jobs/", { params })),

  /** All jobs, following pagination (page_size=100). Used by the
      dashboard charts, which aggregate client-side from real data. */
  fetchAllJobs: async (params = {}) => {
    const out = [];
    let page = 1;
    for (;;) {
      const data = await unwrap(
        client.get("/jobs/", { params: { ...params, page, page_size: 100 } }),
      );
      out.push(...(data.results || []));
      if (!data.next || page >= 50) break;
      page += 1;
    }
    return out;
  },

  searchJobs: (q, params = {}) =>
    unwrap(client.get("/jobs/search/", { params: { q, ...params } })),
  getJob: (id) => unwrap(client.get(`/jobs/${id}/`)),
  getRecent: (params = {}) => unwrap(client.get("/jobs/recent/", { params })),
  getInternships: (params = {}) =>
    unwrap(client.get("/jobs/internships/", { params })),
  getRemote: (params = {}) => unwrap(client.get("/jobs/remote/", { params })),
  getFresher: (params = {}) =>
    unwrap(client.get("/jobs/fresher/", { params })),
  getExpiring: (params = {}) =>
    unwrap(client.get("/jobs/expiring/", { params })),

  // getSources stays: Search.jsx derives the Nepali list from it
  // internally for the "Nepali companies only" toggle — no source
  // name is ever displayed from it. The per-source admin helpers
  // (getSource, getLogs, syncSource, toggleSource) were removed
  // 2026-12-07 with the Sources / Scraper Logs pages: source and
  // scraper-log info is Django-admin-only now.
  getSources: () => unwrap(client.get("/sources/")),

  getBookmarks: (params = {}) =>
    unwrap(client.get("/bookmarks/", { params })),
  addBookmark: (jobId, notes = "") =>
    unwrap(client.post("/bookmarks/", { job_id: jobId, notes })),
  deleteBookmark: (id) => unwrap(client.delete(`/bookmarks/${id}/`)),

  getApplications: (params = {}) =>
    unwrap(client.get("/applications/", { params })),
  createApplication: (data) => unwrap(client.post("/applications/", data)),
  updateApplication: (id, data) =>
    unwrap(client.patch(`/applications/${id}/`, data)),
  deleteApplication: (id) =>
    unwrap(client.delete(`/applications/${id}/`)),
};

export function formatDate(value) {
  if (!value) return "—";
  const d = new Date(value);
  if (Number.isNaN(d.getTime())) return value;
  return d.toLocaleDateString(undefined, {
    year: "numeric",
    month: "short",
    day: "numeric",
  });
}

/** The stored location is the parent city used by the filter; the
    original text as the source stated it lives in
    ``original_location`` and is what the job details page shows.
    Lalitpur and Bhaktapur are their own cities — no valley merge. */
export function displayLocation(location) {
  return (location || "").trim();
}

/** required_skills may arrive as a JSON list or a plain string. */
export function skillList(job) {
  const raw = job?.required_skills;
  if (!raw) return [];
  if (Array.isArray(raw)) return raw.filter(Boolean).map(String);
  return String(raw)
    .split(",")
    .map((s) => s.trim())
    .filter(Boolean);
}
