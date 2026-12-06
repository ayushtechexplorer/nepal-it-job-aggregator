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

export const api = {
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

  /** All scraper logs, following pagination. Small local dataset;
      the Logs page filters client-side over the fetched rows. */
  fetchAllLogs: async (params = {}) => {
    const out = [];
    let page = 1;
    for (;;) {
      const data = await unwrap(
        client.get("/sources/logs/", {
          params: { ...params, page, page_size: 100 },
        }),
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

  getSources: () => unwrap(client.get("/sources/")),
  getSource: (id) => unwrap(client.get(`/sources/${id}/`)),
  getLogs: (params = {}) => unwrap(client.get("/sources/logs/", { params })),
  syncSource: (id) => unwrap(client.post(`/sources/${id}/sync/`)),
  toggleSource: (id) => unwrap(client.post(`/sources/${id}/toggle/`)),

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

export function formatDateTime(value) {
  if (!value) return "—";
  const d = new Date(value);
  if (Number.isNaN(d.getTime())) return value;
  return d.toLocaleString(undefined, {
    year: "numeric",
    month: "short",
    day: "numeric",
    hour: "2-digit",
    minute: "2-digit",
  });
}

/** "3 hours ago" style relative time, for last-sync display. */
export function timeAgo(value) {
  if (!value) return "Never";
  const then = new Date(value).getTime();
  const diff = Date.now() - then;
  if (Number.isNaN(diff) || diff < 0) return "Just now";
  const minutes = Math.floor(diff / 60000);
  if (minutes < 1) return "Just now";
  if (minutes < 60) return `${minutes} min ago`;
  const hours = Math.floor(minutes / 60);
  if (hours < 24) return `${hours} hr ago`;
  const days = Math.floor(hours / 24);
  return `${days} day${days === 1 ? "" : "s"} ago`;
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
