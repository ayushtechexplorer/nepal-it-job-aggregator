import { Briefcase, CalendarClock, Globe, GraduationCap, RefreshCw, Search, Users } from "lucide-react";
import { useEffect, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { api, formatDate, timeAgo } from "../api/client";
import JobCard from "../components/JobCard";
import StatCard from "../components/StatCard";
import { useApiError, useBookmarks } from "../hooks";

export default function Dashboard() {
  const [stats, setStats] = useState(null);
  const [recent, setRecent] = useState([]);
  const [expiring, setExpiring] = useState([]);
  const [query, setQuery] = useState("");
  const { error, showError } = useApiError();
  const { savedMap, toggleSave } = useBookmarks();
  const navigate = useNavigate();

  useEffect(() => {
    let alive = true;
    Promise.all([
      api.getStats(),
      api.getRecent({ page_size: 5 }),
      api.getExpiring({ page_size: 5 }),
    ])
      .then(([s, r, e]) => {
        if (!alive) return;
        setStats(s);
        setRecent(r.results || []);
        setExpiring(e.results || []);
      })
      .catch((err) => alive && showError(err));
    return () => {
      alive = false;
    };
  }, [showError]);

  const submitSearch = (e) => {
    e.preventDefault();
    navigate(query.trim() ? `/search?q=${encodeURIComponent(query.trim())}` : "/search");
  };

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-stone-900">Dashboard</h1>
        <p className="mt-1 text-sm text-stone-500">
          IT jobs and internships collected from permitted sources.
        </p>
      </div>

      {error && (
        <div className="rounded-md border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-800">
          Could not load the dashboard: {error}
        </div>
      )}

      <form onSubmit={submitSearch} className="flex gap-2">
        <div className="relative flex-1">
          <Search className="absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-stone-400" />
          <input
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            placeholder="Search Python Developer, Django, React…"
            aria-label="Search jobs"
            className="w-full rounded-md border border-stone-300 bg-white py-2.5 pl-10 pr-3 text-sm outline-none focus:border-green-600 focus:ring-1 focus:ring-green-600"
          />
        </div>
        <button
          type="submit"
          className="rounded-md bg-green-600 px-5 py-2.5 text-sm font-medium text-white hover:bg-green-700"
        >
          Search
        </button>
      </form>

      <div className="grid grid-cols-2 gap-3 lg:grid-cols-3">
        <StatCard icon={Briefcase} label="Total jobs" value={stats?.total_jobs ?? "—"} sub={`${stats?.active_jobs ?? "—"} active`} />
        <StatCard icon={CalendarClock} label="New today" value={stats?.jobs_added_today ?? "—"} sub="Collected in the last 24 hours" />
        <StatCard icon={GraduationCap} label="Internships" value={stats?.internships ?? "—"} sub="Internship listings" />
        <StatCard icon={Users} label="Fresher jobs" value={stats?.fresher_jobs ?? "—"} sub="Fresher & entry-level" />
        <StatCard icon={Globe} label="Remote jobs" value={stats?.remote_jobs ?? "—"} sub="Remote work arrangement" />
        <StatCard
          icon={RefreshCw}
          label="Last sync"
          value={stats ? timeAgo(stats.last_sync) : "—"}
          sub={stats?.last_sync ? formatDate(stats.last_sync) : "No sync yet"}
        />
      </div>

      <section>
        <div className="mb-3 flex items-center justify-between">
          <h2 className="text-lg font-semibold text-stone-900">Recently collected</h2>
          <Link to="/search?sort=newest" className="text-sm font-medium text-green-700 hover:underline">
            View all →
          </Link>
        </div>
        {recent.length === 0 ? (
          <p className="rounded-lg border border-dashed border-stone-300 bg-white p-6 text-sm text-stone-500">
            No jobs collected yet. Run a sync from the Sources page.
          </p>
        ) : (
          <div className="grid gap-3 lg:grid-cols-2">
            {recent.map((job) => (
              <JobCard key={job.id} job={job} saved={savedMap.has(job.id)} onToggleSave={toggleSave} />
            ))}
          </div>
        )}
      </section>

      <section>
        <div className="mb-3 flex items-center justify-between">
          <h2 className="text-lg font-semibold text-stone-900">Closing soon</h2>
          <Link to="/search?sort=deadline" className="text-sm font-medium text-green-700 hover:underline">
            View all →
          </Link>
        </div>
        {expiring.length === 0 ? (
          <p className="rounded-lg border border-dashed border-stone-300 bg-white p-6 text-sm text-stone-500">
            No deadlines in the next 14 days.
          </p>
        ) : (
          <div className="grid gap-3 lg:grid-cols-2">
            {expiring.map((job) => (
              <JobCard key={job.id} job={job} saved={savedMap.has(job.id)} onToggleSave={toggleSave} />
            ))}
          </div>
        )}
      </section>
    </div>
  );
}
