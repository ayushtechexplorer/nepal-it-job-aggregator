import {
  Bookmark,
  BookmarkCheck,
  Briefcase,
  Building2,
  CalendarDays,
  ExternalLink,
  Eye,
  MapPin,
} from "lucide-react";
import { useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { displayLocation, formatDate } from "../api/client";
import { Badge, jobBadgeTone } from "./ui";

export function formatSalary(job) {
  const { salary_min: min, salary_max: max, salary_currency: cur } = job;
  if (min == null && max == null) return null;
  const fmt = (v) => Number(v).toLocaleString(undefined, { maximumFractionDigits: 0 });
  const c = cur ? `${cur} ` : "";
  if (min != null && max != null) return `${c}${fmt(min)} – ${fmt(max)}`;
  if (min != null) return `From ${c}${fmt(min)}`;
  return `Up to ${c}${fmt(max)}`;
}

/** A value counts as "present" for a chip only when it is set and
    not a "not specified" placeholder. */
function hasValue(value) {
  return !!value && String(value).trim().toLowerCase() !== "not specified";
}

/** One job as a card in the listings grid. Equal heights: the card is
    a full-height flex column and the footer sits at the bottom. */
export default function JobCard({ job, saved, onToggleSave, onQuickView }) {
  const [popping, setPopping] = useState(false);
  const navigate = useNavigate();
  const applyUrl = job.application_url || job.original_job_url;
  const salary = formatSalary(job);
  const location = displayLocation(job.original_location || job.location) || "Location not specified";
  const excerpt = (job.description || "").trim();

  const handleSave = (e) => {
    e.stopPropagation();
    setPopping(true);
    window.setTimeout(() => setPopping(false), 350);
    onToggleSave && onToggleSave(job);
  };

  const handleCardClick = (e) => {
    if (e.target.closest("button, a")) return;
    navigate(`/jobs/${job.id}`);
  };

  return (
    <article
      onClick={handleCardClick}
      className="flex h-full cursor-pointer flex-col rounded-xl border border-line bg-surface p-5 shadow-sm transition-all duration-200 hover:-translate-y-0.5 hover:border-accent/50 hover:shadow-md"
    >
      <div className="flex items-start justify-between gap-3">
        <div className="min-w-0">
          <Link
            to={`/jobs/${job.id}`}
            onClick={(e) => e.stopPropagation()}
            className="text-base font-semibold leading-snug text-ink hover:text-accent-ink"
          >
            {job.title}
          </Link>
          <p className="mt-1 flex items-center gap-1.5 text-sm text-ink-2">
            <Building2 className="h-4 w-4 shrink-0 text-muted" />
            <span className="truncate">{job.company_name}</span>
          </p>
        </div>
        <button
          type="button"
          onClick={handleSave}
          title={saved ? "Remove bookmark" : "Save this job"}
          aria-label={saved ? "Remove bookmark" : "Save this job"}
          aria-pressed={saved}
          className={`shrink-0 rounded-lg border p-2 transition-colors ${
            saved
              ? "border-accent/50 bg-accent-soft text-accent-ink"
              : "border-line text-muted hover:border-accent hover:text-accent-ink"
          }`}
        >
          <span className={popping ? "anim-pop block" : "block"}>
            {saved ? (
              <BookmarkCheck className="h-4 w-4" />
            ) : (
              <Bookmark className="h-4 w-4" />
            )}
          </span>
        </button>
      </div>

      <div className="mt-3 flex flex-wrap gap-1.5">
        <Badge tone="stone">{job.job_category || "Other IT Roles"}</Badge>
        {hasValue(job.experience_level) && (
          <Badge tone={jobBadgeTone(job.experience_level)}>
            {job.experience_level}
          </Badge>
        )}
        {hasValue(job.work_arrangement) && (
          <Badge tone={jobBadgeTone(job.work_arrangement)}>
            {job.work_arrangement}
          </Badge>
        )}
        {hasValue(job.job_type) && (
          <Badge tone="stone" className="capitalize">
            {job.job_type}
          </Badge>
        )}
        {job.job_type === "internship" && <Badge tone="emerald">Internship</Badge>}
      </div>

      <div className="mt-3 flex flex-wrap items-center gap-x-4 gap-y-1 text-sm text-ink-2">
        <span className="flex items-center gap-1.5">
          <MapPin className="h-4 w-4 text-muted" />
          {location}
        </span>
        <span className="text-sm text-ink-2">
          Salary:{" "}
          {salary ? (
            <span className="font-medium text-ink">{salary}</span>
          ) : (
            <span className="text-muted">Not specified</span>
          )}
        </span>
      </div>

      {excerpt && (
        <p className="mt-3 line-clamp-3 text-sm leading-relaxed text-ink-2">
          {excerpt}
        </p>
      )}

      <div className="mt-auto pt-4">
        <div className="flex flex-wrap items-center gap-x-4 gap-y-1 border-t border-line pt-3 text-sm text-ink-2">
          <span className="flex items-center gap-1.5">
            <CalendarDays className="h-4 w-4 text-muted" />
            Posted {formatDate(job.posted_date)}
          </span>
          {job.deadline && (
            <span className="flex items-center gap-1.5 text-warning">
              <CalendarDays className="h-4 w-4" />
              Deadline {formatDate(job.deadline)}
            </span>
          )}
        </div>

        <div className="mt-3 flex flex-wrap items-center gap-2">
          {onQuickView && (
            <button
              type="button"
              onClick={(e) => {
                e.stopPropagation();
                onQuickView(job);
              }}
              className="flex items-center gap-1 rounded-lg border border-line px-3 py-1.5 text-sm font-medium text-ink-2 transition-colors hover:border-accent hover:text-accent-ink"
            >
              <Eye className="h-3.5 w-3.5" />
              Quick view
            </button>
          )}
          <Link
            to={`/jobs/${job.id}`}
            onClick={(e) => e.stopPropagation()}
            className="rounded-lg border border-line px-3 py-1.5 text-sm font-medium text-ink-2 transition-colors hover:border-accent hover:text-accent-ink"
          >
            View Details
          </Link>
          {applyUrl && (
            <a
              href={applyUrl}
              target="_blank"
              rel="noreferrer"
              onClick={(e) => e.stopPropagation()}
              className="flex items-center gap-1 rounded-lg bg-emerald-600 px-3 py-1.5 text-sm font-medium text-white transition-colors hover:bg-emerald-700"
            >
              <ExternalLink className="h-3.5 w-3.5" />
              Apply Now
            </a>
          )}
        </div>

        {job.is_expired && (
          <p className="mt-2 flex items-center gap-1.5 text-xs font-medium text-danger">
            <Briefcase className="h-3.5 w-3.5" /> This listing has expired.
          </p>
        )}
      </div>
    </article>
  );
}
