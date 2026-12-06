import { ArrowLeft, Bookmark, BookmarkCheck, Building2, CalendarDays, ClipboardList, ExternalLink, MapPin } from "lucide-react";
import { useEffect, useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import { api, formatDate, skillList } from "../api/client";
import { useApiError, useBookmarks } from "../hooks";

export default function JobDetails() {
  const { id } = useParams();
  const [job, setJob] = useState(null);
  const [loading, setLoading] = useState(true);
  const [tracking, setTracking] = useState(false);
  const [tracked, setTracked] = useState(false);
  const { error, showError, setError } = useApiError();
  const { savedMap, toggleSave } = useBookmarks();
  const navigate = useNavigate();

  useEffect(() => {
    let alive = true;
    setLoading(true);
    setError("");
    api
      .getJob(id)
      .then((data) => alive && setJob(data))
      .catch((err) => alive && showError(err))
      .finally(() => alive && setLoading(false));
    return () => {
      alive = false;
    };
  }, [id, setError, showError]);

  const applyUrl = job?.application_url || job?.original_job_url;
  const saved = job ? savedMap.has(job.id) : false;

  const trackApplication = async () => {
    if (!job) return;
    setTracking(true);
    try {
      await api.createApplication({ job_id: job.id, application_status: "Interested" });
      setTracked(true);
    } catch (err) {
      showError(err);
    } finally {
      setTracking(false);
    }
  };

  if (loading) return <p className="text-sm text-stone-500">Loading job…</p>;

  if (error || !job) {
    return (
      <div>
        <Link to="/search" className="text-sm font-medium text-green-700 hover:underline">
          ← Back to search
        </Link>
        <div className="mt-4 rounded-md border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-800">
          Could not load this job: {error || "Not found."}
        </div>
      </div>
    );
  }

  const skills = skillList(job);

  return (
    <div className="space-y-5">
      <Link to="/search" className="flex items-center gap-1 text-sm font-medium text-green-700 hover:underline">
        <ArrowLeft className="h-4 w-4" /> Back to search
      </Link>

      <div className="rounded-lg border border-stone-200 bg-white p-6 shadow-sm">
        <div className="flex flex-wrap items-start justify-between gap-3">
          <div>
            <h1 className="text-2xl font-bold text-stone-900">{job.title}</h1>
            <p className="mt-1 flex items-center gap-1.5 text-stone-600">
              <Building2 className="h-4 w-4 text-stone-400" />
              {job.company_name}
            </p>
          </div>
          <button
            type="button"
            onClick={() => toggleSave(job)}
            className="flex items-center gap-1.5 rounded-md border border-stone-200 px-3 py-2 text-sm font-medium text-stone-700 hover:border-green-600 hover:text-green-700"
          >
            {saved ? <BookmarkCheck className="h-4 w-4 text-green-700" /> : <Bookmark className="h-4 w-4" />}
            {saved ? "Saved" : "Save job"}
          </button>
        </div>

        <div className="mt-4 flex flex-wrap gap-1.5">
          {[job.job_category, job.experience_level, job.work_arrangement, job.job_type].filter(Boolean).map((t) => (
            <span key={t} className="rounded-full bg-stone-100 px-2.5 py-0.5 text-xs font-medium text-stone-700">
              {t}
            </span>
          ))}
        </div>

        <dl className="mt-5 grid gap-x-6 gap-y-3 text-sm sm:grid-cols-2">
          <div>
            <dt className="text-stone-500">Location</dt>
            <dd className="mt-0.5 flex items-center gap-1.5 font-medium text-stone-900">
              <MapPin className="h-4 w-4 text-stone-400" /> {job.location || "Not specified"}
            </dd>
          </div>
          <div>
            <dt className="text-stone-500">Source</dt>
            <dd className="mt-0.5 font-medium text-stone-900">{job.source_name || "—"}</dd>
          </div>
          <div>
            <dt className="text-stone-500">Posted</dt>
            <dd className="mt-0.5 flex items-center gap-1.5 font-medium text-stone-900">
              <CalendarDays className="h-4 w-4 text-stone-400" /> {formatDate(job.posted_date)}
            </dd>
          </div>
          <div>
            <dt className="text-stone-500">Deadline</dt>
            <dd className="mt-0.5 font-medium text-stone-900">{job.deadline ? formatDate(job.deadline) : "Not stated"}</dd>
          </div>
          {(job.salary_min || job.salary_max) && (
            <div>
              <dt className="text-stone-500">Salary</dt>
              <dd className="mt-0.5 font-medium text-stone-900">
                {job.salary_min ? `${job.salary_min}` : ""}{job.salary_min && job.salary_max ? " – " : ""}{job.salary_max ? `${job.salary_max}` : ""} {job.salary_currency || ""}
              </dd>
            </div>
          )}
          <div>
            <dt className="text-stone-500">Collected</dt>
            <dd className="mt-0.5 font-medium text-stone-900">{formatDate(job.collected_at)}</dd>
          </div>
        </dl>

        {skills.length > 0 && (
          <div className="mt-5">
            <h2 className="text-sm font-semibold text-stone-900">Skills required</h2>
            <div className="mt-2 flex flex-wrap gap-1.5">
              {skills.map((s) => (
                <span key={s} className="rounded-full bg-green-50 px-2.5 py-1 text-xs font-medium text-green-800">
                  {s}
                </span>
              ))}
            </div>
          </div>
        )}

        {job.description && (
          <div className="mt-5">
            <h2 className="text-sm font-semibold text-stone-900">Description</h2>
            <p className="mt-2 whitespace-pre-wrap text-sm leading-relaxed text-stone-700">{job.description}</p>
          </div>
        )}

        {job.requirements && (
          <div className="mt-5">
            <h2 className="text-sm font-semibold text-stone-900">Requirements</h2>
            <p className="mt-2 whitespace-pre-wrap text-sm leading-relaxed text-stone-700">{job.requirements}</p>
          </div>
        )}

        {job.other_source_links && job.other_source_links.length > 0 && (
          <div className="mt-5">
            <h2 className="text-sm font-semibold text-stone-900">Also listed on</h2>
            <ul className="mt-2 space-y-1">
              {job.other_source_links.map((link, i) => (
                <li key={i}>
                  <a href={typeof link === "string" ? link : link.url} target="_blank" rel="noreferrer" className="text-sm text-green-700 hover:underline">
                    {typeof link === "string" ? link : link.source || link.url}
                  </a>
                </li>
              ))}
            </ul>
          </div>
        )}

        {job.attribution && (
          <p className="mt-5 rounded-md bg-stone-50 px-3 py-2 text-xs text-stone-500">
            {job.attribution.url ? (
              <a href={job.attribution.url} target="_blank" rel="noreferrer" className="text-green-700 hover:underline">
                {job.attribution.text}
              </a>
            ) : (
              job.attribution.text
            )}
          </p>
        )}

        <div className="mt-6 flex flex-wrap gap-2 border-t border-stone-100 pt-4">
          {applyUrl && (
            <a
              href={applyUrl}
              target="_blank"
              rel="noreferrer"
              className="flex items-center gap-1.5 rounded-md bg-green-600 px-4 py-2 text-sm font-medium text-white hover:bg-green-700"
            >
              <ExternalLink className="h-4 w-4" /> Apply on Original Website
            </a>
          )}
          {tracked ? (
            <button
              type="button"
              onClick={() => navigate("/applications")}
              className="flex items-center gap-1.5 rounded-md border border-green-600 px-4 py-2 text-sm font-medium text-green-700"
            >
              <ClipboardList className="h-4 w-4" /> Added to tracker — view it
            </button>
          ) : (
            <button
              type="button"
              onClick={trackApplication}
              disabled={tracking}
              className="flex items-center gap-1.5 rounded-md border border-stone-300 px-4 py-2 text-sm font-medium text-stone-700 hover:border-green-600 hover:text-green-700 disabled:opacity-50"
            >
              <ClipboardList className="h-4 w-4" /> Track this application
            </button>
          )}
        </div>
        {error && (
          <p className="mt-3 text-sm text-red-700">{error}</p>
        )}
      </div>
    </div>
  );
}
