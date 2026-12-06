import {
  ArrowLeft,
  Bookmark,
  BookmarkCheck,
  Building2,
  CalendarDays,
  ClipboardList,
  ExternalLink,
  Link2,
  MapPin,
  Share2,
} from "lucide-react";
import { useEffect, useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import { api, formatDate, skillList } from "../api/client";
import { formatSalary } from "../components/JobCard";
import { Badge, EmptyState, ErrorBanner, Skeleton, jobBadgeTone } from "../components/ui";
import { useToast } from "../context/ToastContext";
import { useApiError, useBookmarks } from "../hooks";

export default function JobDetails() {
  const { id } = useParams();
  const [job, setJob] = useState(null);
  const [loading, setLoading] = useState(true);
  const [tracking, setTracking] = useState(false);
  const [tracked, setTracked] = useState(null);
  const { error, showError, setError } = useApiError();
  const { savedMap, toggleSave } = useBookmarks();
  const { toast } = useToast();
  const navigate = useNavigate();

  useEffect(() => {
    let alive = true;
    setLoading(true);
    setError("");
    Promise.all([
      api.getJob(id),
      api.getApplications({ page_size: 100 }).catch(() => ({ results: [] })),
    ])
      .then(([data, apps]) => {
        if (!alive) return;
        setJob(data);
        const row = (apps.results || []).find((a) => a.job && a.job.id === Number(id));
        setTracked(row || null);
      })
      .catch((err) => alive && showError(err))
      .finally(() => alive && setLoading(false));
    return () => {
      alive = false;
    };
  }, [id, setError, showError]);

  const applyUrl = job?.application_url || job?.original_job_url;
  const saved = job ? savedMap.has(job.id) : false;

  const handleToggleSave = async () => {
    if (!job) return;
    try {
      await toggleSave(job);
      toast(saved ? "Removed from saved jobs." : "Saved. Find it under Saved Jobs.", "success");
    } catch {
      toast("Could not save that job. Try again.", "error");
    }
  };

  const trackApplication = async () => {
    if (!job) return;
    setTracking(true);
    try {
      const row = await api.createApplication({ job_id: job.id, application_status: "Interested" });
      setTracked(row);
      toast("Added to your application tracker.", "success");
    } catch (err) {
      showError(err);
    } finally {
      setTracking(false);
    }
  };

  const copyLink = async () => {
    const url = window.location.href;
    try {
      await navigator.clipboard.writeText(url);
      toast("Job link copied to clipboard.", "success");
    } catch {
      const ta = document.createElement("textarea");
      ta.value = url;
      document.body.appendChild(ta);
      ta.select();
      document.execCommand("copy");
      document.body.removeChild(ta);
      toast("Job link copied to clipboard.", "success");
    }
  };

  const shareJob = async () => {
    if (!job) return;
    if (navigator.share) {
      try {
        await navigator.share({ title: job.title, text: `${job.title} at ${job.company_name}`, url: window.location.href });
      } catch {
        /* User cancelled the share sheet — not an error. */
      }
    } else {
      copyLink();
    }
  };

  if (loading) {
    return (
      <div className="space-y-5">
        <Skeleton className="h-5 w-32" />
        <Skeleton className="h-72" />
      </div>
    );
  }

  if (error || !job) {
    return (
      <div>
        <Link to="/search" className="text-sm font-medium text-accent-ink hover:underline">
          ← Back to search
        </Link>
        <div className="mt-4">
          <ErrorBanner message={`Could not load this job: ${error || "Not found."}`} />
        </div>
      </div>
    );
  }

  const skills = skillList(job);
  const salary = formatSalary(job);

  return (
    <div className="space-y-5">
      <Link to="/search" className="inline-flex items-center gap-1 text-sm font-medium text-accent-ink hover:underline">
        <ArrowLeft className="h-4 w-4" /> Back to search
      </Link>

      <div className="grid gap-5 lg:grid-cols-[1fr_320px]">
        {/* Main content */}
        <article className="rounded-xl border border-line bg-surface p-6 shadow-sm">
          <h1 className="text-2xl font-bold tracking-tight text-ink">{job.title}</h1>
          <p className="mt-1.5 flex items-center gap-1.5 text-ink-2">
            <Building2 className="h-4 w-4 text-muted" />
            {job.company_name}
          </p>

          <div className="mt-4 flex flex-wrap gap-1.5">
            <Badge tone="stone">{job.job_category || "Other IT Roles"}</Badge>
            <Badge tone={jobBadgeTone(job.experience_level)}>{job.experience_level || "Not specified"}</Badge>
            <Badge tone={jobBadgeTone(job.work_arrangement)}>{job.work_arrangement || "Not specified"}</Badge>
            <Badge tone="stone" className="capitalize">{job.job_type || "not specified"}</Badge>
          </div>

          <dl className="mt-6 grid gap-x-6 gap-y-4 border-t border-line pt-5 text-sm sm:grid-cols-2">
            <div>
              <dt className="text-muted">Location</dt>
              <dd className="mt-0.5 flex items-center gap-1.5 font-medium text-ink">
                <MapPin className="h-4 w-4 text-muted" /> {job.location || "Not specified"}
              </dd>
            </div>
            <div>
              <dt className="text-muted">Source</dt>
              <dd className="mt-0.5 font-medium text-ink">{job.source_name || "—"}</dd>
            </div>
            <div>
              <dt className="text-muted">Posted</dt>
              <dd className="mt-0.5 flex items-center gap-1.5 font-medium text-ink">
                <CalendarDays className="h-4 w-4 text-muted" /> {formatDate(job.posted_date)}
              </dd>
            </div>
            <div>
              <dt className="text-muted">Deadline</dt>
              <dd className="mt-0.5 font-medium text-ink">{job.deadline ? formatDate(job.deadline) : "Not stated"}</dd>
            </div>
            {salary && (
              <div>
                <dt className="text-muted">Salary</dt>
                <dd className="mt-0.5 font-medium text-ink">{salary}</dd>
              </div>
            )}
            <div>
              <dt className="text-muted">Collected</dt>
              <dd className="mt-0.5 font-medium text-ink">{formatDate(job.collected_at)}</dd>
            </div>
          </dl>

          {skills.length > 0 && (
            <div className="mt-6">
              <h2 className="text-sm font-semibold text-ink">Skills required</h2>
              <div className="mt-2 flex flex-wrap gap-1.5">
                {skills.map((s) => (
                  <Badge key={s} tone="emerald">{s}</Badge>
                ))}
              </div>
            </div>
          )}

          {job.description ? (
            <div className="mt-6">
              <h2 className="text-sm font-semibold text-ink">Description</h2>
              <p className="mt-2 whitespace-pre-wrap text-sm leading-relaxed text-ink-2">{job.description}</p>
            </div>
          ) : (
            <div className="mt-6">
              <EmptyState title="No description provided" body="This source did not include a description. Use the original listing for the full details." />
            </div>
          )}

          {job.requirements && (
            <div className="mt-6">
              <h2 className="text-sm font-semibold text-ink">Requirements</h2>
              <p className="mt-2 whitespace-pre-wrap text-sm leading-relaxed text-ink-2">{job.requirements}</p>
            </div>
          )}

          {job.other_source_links && job.other_source_links.length > 0 && (
            <div className="mt-6">
              <h2 className="text-sm font-semibold text-ink">Also listed on</h2>
              <ul className="mt-2 space-y-1">
                {job.other_source_links.map((link, i) => (
                  <li key={i}>
                    <a href={typeof link === "string" ? link : link.url} target="_blank" rel="noreferrer" className="text-sm text-accent-ink hover:underline">
                      {typeof link === "string" ? link : link.source || link.url}
                    </a>
                  </li>
                ))}
              </ul>
            </div>
          )}

          {job.attribution && (
            <p className="mt-6 rounded-lg bg-surface-2 px-3 py-2 text-xs text-muted">
              {job.attribution.url ? (
                <a href={job.attribution.url} target="_blank" rel="noreferrer" className="text-accent-ink hover:underline">
                  {job.attribution.text}
                </a>
              ) : (
                job.attribution.text
              )}
            </p>
          )}
        </article>

        {/* Sidebar */}
        <aside className="h-fit space-y-3 lg:sticky lg:top-[65px]">
          <div className="rounded-xl border border-line bg-surface p-5 shadow-sm">
            <div className="grid gap-2">
              {applyUrl && (
                <a
                  href={applyUrl}
                  target="_blank"
                  rel="noreferrer"
                  className="flex items-center justify-center gap-1.5 rounded-lg bg-emerald-600 px-4 py-2.5 text-sm font-medium text-white transition-colors hover:bg-emerald-700"
                >
                  <ExternalLink className="h-4 w-4" /> Apply on Original Website
                </a>
              )}
              <button
                type="button"
                onClick={handleToggleSave}
                className={`flex items-center justify-center gap-1.5 rounded-lg border px-4 py-2.5 text-sm font-medium transition-colors ${
                  saved
                    ? "border-accent/50 bg-accent-soft text-accent-ink"
                    : "border-line text-ink-2 hover:border-accent hover:text-accent-ink"
                }`}
              >
                {saved ? <BookmarkCheck className="h-4 w-4" /> : <Bookmark className="h-4 w-4" />}
                {saved ? "Saved" : "Save job"}
              </button>
              {tracked ? (
                <button
                  type="button"
                  onClick={() => navigate("/applications")}
                  className="flex items-center justify-center gap-1.5 rounded-lg border border-accent/50 bg-accent-soft px-4 py-2.5 text-sm font-medium text-accent-ink"
                >
                  <ClipboardList className="h-4 w-4" />
                  Tracking · {tracked.application_status} — view it
                </button>
              ) : (
                <button
                  type="button"
                  onClick={trackApplication}
                  disabled={tracking}
                  className="flex items-center justify-center gap-1.5 rounded-lg border border-line px-4 py-2.5 text-sm font-medium text-ink-2 transition-colors hover:border-accent hover:text-accent-ink disabled:opacity-50"
                >
                  <ClipboardList className="h-4 w-4" /> Track this application
                </button>
              )}
              <div className="grid grid-cols-2 gap-2">
                <button
                  type="button"
                  onClick={copyLink}
                  className="flex items-center justify-center gap-1.5 rounded-lg border border-line px-3 py-2 text-sm font-medium text-ink-2 transition-colors hover:border-accent hover:text-accent-ink"
                >
                  <Link2 className="h-4 w-4" /> Copy link
                </button>
                <button
                  type="button"
                  onClick={shareJob}
                  className="flex items-center justify-center gap-1.5 rounded-lg border border-line px-3 py-2 text-sm font-medium text-ink-2 transition-colors hover:border-accent hover:text-accent-ink"
                >
                  <Share2 className="h-4 w-4" /> Share
                </button>
              </div>
            </div>
            {error && <p className="mt-3 text-sm text-danger">{error}</p>}
          </div>

          <div className="rounded-xl border border-line bg-surface p-5 shadow-sm">
            <h2 className="text-sm font-semibold text-ink">About this posting</h2>
            <dl className="mt-3 space-y-2.5 text-sm">
              <div className="flex justify-between gap-3">
                <dt className="text-muted">Source</dt>
                <dd className="font-medium text-ink">{job.source_name || "—"}</dd>
              </div>
              <div className="flex justify-between gap-3">
                <dt className="text-muted">Job ID</dt>
                <dd className="font-medium text-ink">#{job.id}</dd>
              </div>
              <div className="flex justify-between gap-3">
                <dt className="text-muted">Posted</dt>
                <dd className="font-medium text-ink">{formatDate(job.posted_date)}</dd>
              </div>
              <div className="flex justify-between gap-3">
                <dt className="text-muted">Last seen</dt>
                <dd className="font-medium text-ink">{formatDate(job.last_seen_at)}</dd>
              </div>
              <div className="flex justify-between gap-3">
                <dt className="text-muted">Status</dt>
                <dd className="font-medium text-ink">
                  {job.is_expired ? "Expired" : job.is_active ? "Active" : "Inactive"}
                </dd>
              </div>
            </dl>
          </div>
        </aside>
      </div>
    </div>
  );
}
