import { Bookmark, BookmarkCheck, Briefcase, Building2, CalendarDays, ExternalLink, MapPin } from "lucide-react";
import { Link } from "react-router-dom";
import { formatDate } from "../api/client";

function badgeTone(text) {
  if (!text) return "bg-stone-100 text-stone-600";
  const t = text.toLowerCase();
  if (t === "internship") return "bg-emerald-100 text-emerald-800";
  if (t === "remote") return "bg-sky-100 text-sky-800";
  if (t === "fresher" || t === "entry-level" || t === "junior")
    return "bg-amber-100 text-amber-800";
  if (t === "senior" || t === "experienced") return "bg-violet-100 text-violet-800";
  return "bg-stone-100 text-stone-600";
}

export default function JobCard({ job, saved, onToggleSave }) {
  const applyUrl = job.application_url || job.original_job_url;
  return (
    <article className="rounded-lg border border-stone-200 bg-white p-5 shadow-sm">
      <div className="flex items-start justify-between gap-3">
        <div className="min-w-0">
          <Link
            to={`/jobs/${job.id}`}
            className="text-base font-semibold text-stone-900 hover:text-green-700"
          >
            {job.title}
          </Link>
          <p className="mt-1 flex items-center gap-1.5 text-sm text-stone-600">
            <Building2 className="h-4 w-4 shrink-0 text-stone-400" />
            <span className="truncate">{job.company_name}</span>
          </p>
        </div>
        <button
          type="button"
          onClick={() => onToggleSave && onToggleSave(job)}
          title={saved ? "Remove bookmark" : "Save this job"}
          aria-label={saved ? "Remove bookmark" : "Save this job"}
          className="shrink-0 rounded-md border border-stone-200 p-2 text-stone-500 hover:border-green-600 hover:text-green-700"
        >
          {saved ? (
            <BookmarkCheck className="h-4 w-4 text-green-700" />
          ) : (
            <Bookmark className="h-4 w-4" />
          )}
        </button>
      </div>

      <div className="mt-3 flex flex-wrap gap-1.5">
        <span className="rounded-full bg-stone-100 px-2.5 py-0.5 text-xs font-medium text-stone-700">
          {job.job_category || "Other IT Roles"}
        </span>
        <span className={`rounded-full px-2.5 py-0.5 text-xs font-medium ${badgeTone(job.experience_level)}`}>
          {job.experience_level || "Not specified"}
        </span>
        <span className={`rounded-full px-2.5 py-0.5 text-xs font-medium ${badgeTone(job.work_arrangement)}`}>
          {job.work_arrangement || "Not specified"}
        </span>
        <span className="rounded-full bg-stone-100 px-2.5 py-0.5 text-xs font-medium capitalize text-stone-700">
          {job.job_type || "not specified"}
        </span>
      </div>

      <div className="mt-3 flex flex-wrap items-center gap-x-4 gap-y-1 text-sm text-stone-600">
        <span className="flex items-center gap-1.5">
          <MapPin className="h-4 w-4 text-stone-400" />
          {job.location || "Location not specified"}
        </span>
        <span className="flex items-center gap-1.5">
          <CalendarDays className="h-4 w-4 text-stone-400" />
          Posted {formatDate(job.posted_date)}
        </span>
        {job.deadline && (
          <span className="flex items-center gap-1.5 text-amber-700">
            <CalendarDays className="h-4 w-4 text-amber-500" />
            Deadline {formatDate(job.deadline)}
          </span>
        )}
      </div>

      <div className="mt-4 flex items-center justify-between border-t border-stone-100 pt-3">
        <span className="text-xs text-stone-500">
          via {job.source_name || "unknown source"}
        </span>
        <div className="flex items-center gap-2">
          <Link
            to={`/jobs/${job.id}`}
            className="rounded-md border border-stone-200 px-3 py-1.5 text-sm font-medium text-stone-700 hover:border-green-600 hover:text-green-700"
          >
            Details
          </Link>
          {applyUrl && (
            <a
              href={applyUrl}
              target="_blank"
              rel="noreferrer"
              className="flex items-center gap-1 rounded-md bg-green-600 px-3 py-1.5 text-sm font-medium text-white hover:bg-green-700"
            >
              <ExternalLink className="h-3.5 w-3.5" />
              View original
            </a>
          )}
        </div>
      </div>

      {job.is_expired && (
        <p className="mt-2 flex items-center gap-1.5 text-xs font-medium text-red-700">
          <Briefcase className="h-3.5 w-3.5" /> This listing has expired.
        </p>
      )}
    </article>
  );
}
