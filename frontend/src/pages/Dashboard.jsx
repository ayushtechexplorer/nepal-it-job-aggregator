import {
  Briefcase,
  CalendarClock,
  ClipboardList,
  Globe,
  GraduationCap,
  RefreshCw,
  Search,
  Users,
} from "lucide-react";
import { useEffect, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { api, formatDate, timeAgo } from "../api/client";
import { useAllJobs, useApiError, useBookmarks } from "../hooks";
import FilterBar, { NEPALI_SOURCES } from "../components/FilterBar";
import JobCard from "../components/JobCard";
import QuickView from "../components/QuickView";
import StatCard from "../components/StatCard";
import {
  CategoryPie,
  ChartCard,
  ExperienceBars,
  JobsOverTimeChart,
  LocationBars,
  SourceBars,
} from "../components/charts";
import { EmptyState, ErrorBanner, Skeleton } from "../components/ui";
import { useToast } from "../context/ToastContext";

const RANGES = [7, 14, 30];

export default function Dashboard() {
  const [stats, setStats] = useState(null);
  const [recent, setRecent] = useState([]);
  const [expiring, setExpiring] = useState([]);
  const [loading, setLoading] = useState(true);
  const [query, setQuery] = useState("");
  const [range, setRange] = useState(14);
  const [quickView, setQuickView] = useState(null);
  const [dashFilters, setDashFilters] = useState({ category: "", location: "", source: "" });
  const [nepali, setNepali] = useState(true);
  const [sources, setSources] = useState([]);
  const { error, showError } = useApiError();
  const { savedMap, toggleSave } = useBookmarks();
  const { jobs: allJobs, loading: chartsLoading } = useAllJobs();
  const { toast } = useToast();
  const navigate = useNavigate();

  useEffect(() => {
    let alive = true;
    setLoading(true);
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
      .catch((err) => alive && showError(err))
      .finally(() => alive && setLoading(false));
    return () => {
      alive = false;
    };
  }, [showError]);

  useEffect(() => {
    api.getSources().then((data) => setSources(data.results || [])).catch(() => {});
  }, []);

  const submitSearch = (e) => {
    e.preventDefault();
    const params = new URLSearchParams();
    if (query.trim()) params.set("q", query.trim());
    Object.entries(dashFilters).forEach(([key, value]) => {
      if (value) params.set(key, value);
    });
    if (!nepali) params.set("nepali", "0");
    const qs = params.toString();
    navigate(qs ? `/search?${qs}` : "/search");
  };

  const handleToggleNepali = (on) => {
    setNepali(on);
    if (on && dashFilters.source && !NEPALI_SOURCES.includes(dashFilters.source)) {
      setDashFilters((f) => ({ ...f, source: "" }));
    }
  };

  const handleToggleSave = async (job) => {
    const wasSaved = savedMap.has(job.id);
    try {
      await toggleSave(job);
      toast(wasSaved ? "Removed from saved jobs." : "Saved. Find it under Saved Jobs.", "success");
    } catch {
      toast("Could not save that job. Try again.", "error");
    }
  };

  const stat = (key) => (stats ? stats[key] : null);

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold tracking-tight text-ink">Dashboard</h1>
        <p className="mt-1 text-sm text-muted">
          IT jobs and internships collected from permitted sources.
        </p>
      </div>

      {error && <ErrorBanner message={`Could not load the dashboard: ${error}`} />}

      <form onSubmit={submitSearch} className="space-y-3" role="search">
        <div className="flex gap-2">
          <div className="relative flex-1">
            <Search className="absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-muted" />
            <input
              value={query}
              onChange={(e) => setQuery(e.target.value)}
              placeholder="Search Python Developer, Django, React…"
              aria-label="Search jobs"
              className="w-full rounded-lg border border-line bg-surface py-2.5 pl-10 pr-3 text-sm text-ink outline-none transition-colors placeholder:text-muted focus:border-accent focus:ring-2 focus:ring-accent/20"
            />
          </div>
          <button
            type="submit"
            className="rounded-lg bg-emerald-600 px-5 py-2.5 text-sm font-medium text-white transition-colors hover:bg-emerald-700"
          >
            Search
          </button>
        </div>
        <FilterBar
          filters={dashFilters}
          onChange={(patch) => setDashFilters((f) => ({ ...f, ...patch }))}
          nepali={nepali}
          onToggleNepali={handleToggleNepali}
          sources={sources}
        />
      </form>

      <div className="grid grid-cols-2 gap-3 lg:grid-cols-4">
        <StatCard icon={Briefcase} label="Total jobs" value={stat("total_jobs") ?? "—"} sub={`${stat("active_jobs") ?? "—"} active`} to="/search" loading={loading} />
        <StatCard icon={CalendarClock} label="New today" value={stat("jobs_added_today") ?? "—"} sub="Collected in the last 24 hours" to="/search?sort=newest" loading={loading} />
        <StatCard icon={GraduationCap} label="Internships" value={stat("internships") ?? "—"} sub="Internship listings" to="/search?job_type=internship" loading={loading} />
        <StatCard icon={Users} label="Fresher jobs" value={stat("fresher_jobs") ?? "—"} sub="Fresher & entry-level" to="/search?experience_level=Fresher" loading={loading} />
        <StatCard icon={Globe} label="Remote jobs" value={stat("remote_jobs") ?? "—"} sub="Remote work arrangement" to="/search?work_arrangement=Remote" loading={loading} />
        <StatCard icon={Briefcase} label="Saved jobs" value={stat("saved_jobs") ?? "—"} sub="Your bookmarks" to="/saved" loading={loading} />
        <StatCard icon={ClipboardList} label="Applications" value={stat("applications_submitted") ?? "—"} sub="Submitted so far" to="/applications" loading={loading} />
        <StatCard
          icon={RefreshCw}
          label="Last sync"
          value={stats ? timeAgo(stats.last_sync) : "—"}
          sub={stats?.last_sync ? formatDate(stats.last_sync) : "No sync yet"}
          to="/sources"
          loading={loading}
        />
      </div>

      <section aria-label="Analytics">
        <div className="mb-3 flex items-center justify-between">
          <h2 className="text-lg font-semibold text-ink">Analytics</h2>
          <span className="text-xs text-muted">
            {chartsLoading ? "Loading charts…" : `${allJobs.length} jobs analysed`}
          </span>
        </div>
        {chartsLoading ? (
          <div className="grid gap-3 lg:grid-cols-2">
            <Skeleton className="h-72" />
            <Skeleton className="h-72" />
          </div>
        ) : (
          <div className="grid gap-3 lg:grid-cols-2">
            <ChartCard
              title="Jobs collected over time"
              subtitle="New listings per day, from real collection dates"
              empty={allJobs.length === 0}
              actions={
                <div className="flex gap-1" role="group" aria-label="Date range">
                  {RANGES.map((d) => (
                    <button
                      key={d}
                      type="button"
                      onClick={() => setRange(d)}
                      aria-pressed={range === d}
                      className={`rounded-md px-2.5 py-1 text-xs font-medium transition-colors ${
                        range === d
                          ? "bg-accent-soft text-accent-ink"
                          : "text-muted hover:bg-surface-2 hover:text-ink"
                      }`}
                    >
                      {d}d
                    </button>
                  ))}
                </div>
              }
            >
              <JobsOverTimeChart jobs={allJobs} days={range} />
            </ChartCard>
            <ChartCard title="Jobs by category" subtitle="Share of collected listings" empty={allJobs.length === 0}>
              <CategoryPie jobs={allJobs} />
            </ChartCard>
            <ChartCard title="Jobs by source" subtitle="Which sites the listings came from" empty={allJobs.length === 0}>
              <SourceBars jobs={allJobs} />
            </ChartCard>
            <ChartCard title="Jobs by location" subtitle="Top locations in the collection" empty={allJobs.length === 0}>
              <LocationBars jobs={allJobs} />
            </ChartCard>
            <div className="lg:col-span-2">
              <ChartCard title="Experience-level distribution" subtitle="What level the listings ask for" empty={allJobs.length === 0}>
                <ExperienceBars jobs={allJobs} />
              </ChartCard>
            </div>
          </div>
        )}
      </section>

      <section>
        <div className="mb-3 flex items-center justify-between">
          <h2 className="text-lg font-semibold text-ink">Recently collected</h2>
          <Link to="/search?sort=newest" className="text-sm font-medium text-accent-ink hover:underline">
            View all →
          </Link>
        </div>
        {loading ? (
          <div className="grid gap-3 lg:grid-cols-2">
            <Skeleton className="h-40" />
            <Skeleton className="h-40" />
          </div>
        ) : recent.length === 0 ? (
          <EmptyState
            icon={Briefcase}
            title="No jobs collected yet"
            body="Run a sync from the Sources page to collect your first listings."
            action={
              <Link to="/sources" className="rounded-lg bg-emerald-600 px-4 py-2 text-sm font-medium text-white hover:bg-emerald-700">
                Go to Sources
              </Link>
            }
          />
        ) : (
          <div className="grid gap-3 lg:grid-cols-2">
            {recent.map((job) => (
              <JobCard key={job.id} job={job} saved={savedMap.has(job.id)} onToggleSave={handleToggleSave} onQuickView={setQuickView} />
            ))}
          </div>
        )}
      </section>

      <section>
        <div className="mb-3 flex items-center justify-between">
          <h2 className="text-lg font-semibold text-ink">Closing soon</h2>
          <Link to="/search?sort=deadline" className="text-sm font-medium text-accent-ink hover:underline">
            View all →
          </Link>
        </div>
        {loading ? (
          <div className="grid gap-3 lg:grid-cols-2">
            <Skeleton className="h-40" />
            <Skeleton className="h-40" />
          </div>
        ) : expiring.length === 0 ? (
          <EmptyState
            icon={CalendarClock}
            title="No deadlines in the next 14 days"
            body="Listings with an approaching deadline will show up here."
          />
        ) : (
          <div className="grid gap-3 lg:grid-cols-2">
            {expiring.map((job) => (
              <JobCard key={job.id} job={job} saved={savedMap.has(job.id)} onToggleSave={handleToggleSave} onQuickView={setQuickView} />
            ))}
          </div>
        )}
      </section>

      <QuickView
        job={quickView}
        open={!!quickView}
        onClose={() => setQuickView(null)}
        saved={quickView ? savedMap.has(quickView.id) : false}
        onToggleSave={handleToggleSave}
      />
    </div>
  );
}
