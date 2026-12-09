import { Bookmark, BookmarkCheck, ExternalLink } from "lucide-react";
import { Link } from "react-router-dom";
import { formatDate, displayLocation, skillList } from "../api/client";
import { formatSalary } from "./JobCard";
import { Badge, Modal, jobBadgeTone } from "./ui";

/** Quick-view modal for a job: summary, skills, salary, deadline,
    Apply (real URL), Save, and a link to the full details page. */
export default function QuickView({ job, open, onClose, saved, onToggleSave }) {
  if (!job) return null;
  const applyUrl = job.application_url || job.original_job_url;
  const skills = skillList(job);
  const salary = formatSalary(job);
  const excerpt = (job.description || "").trim().slice(0, 420);

  return (
    <Modal open={open} onClose={onClose} title={job.title} wide>
      <p className="text-sm font-medium text-ink-2">
        {job.company_name} · {displayLocation(job.original_location || job.location) || "Location not specified"}
      </p>
      <div className="mt-3 flex flex-wrap gap-1.5">
        <Badge tone="stone">{job.job_category || "Other IT Roles"}</Badge>
        <Badge tone={jobBadgeTone(job.experience_level)}>
          {job.experience_level || "Not specified"}
        </Badge>
        <Badge tone={jobBadgeTone(job.work_arrangement)}>
          {job.work_arrangement || "Not specified"}
        </Badge>
        <Badge tone="stone" className="capitalize">
          {job.job_type || "not specified"}
        </Badge>
      </div>

      <dl className="mt-4 grid gap-x-6 gap-y-2 text-sm sm:grid-cols-3">
        <div>
          <dt className="text-muted">Posted</dt>
          <dd className="mt-0.5 font-medium text-ink">{formatDate(job.posted_date)}</dd>
        </div>
        <div>
          <dt className="text-muted">Deadline</dt>
          <dd className="mt-0.5 font-medium text-ink">
            {job.deadline ? formatDate(job.deadline) : "Not stated"}
          </dd>
        </div>
        <div>
          <dt className="text-muted">Salary</dt>
          <dd className="mt-0.5 font-medium text-ink">{salary || "Not stated"}</dd>
        </div>
      </dl>

      {skills.length > 0 && (
        <div className="mt-4">
          <h3 className="text-sm font-semibold text-ink">Skills</h3>
          <div className="mt-2 flex flex-wrap gap-1.5">
            {skills.slice(0, 10).map((s) => (
              <Badge key={s} tone="emerald">
                {s}
              </Badge>
            ))}
          </div>
        </div>
      )}

      {excerpt && (
        <div className="mt-4">
          <h3 className="text-sm font-semibold text-ink">About this role</h3>
          <p className="mt-1.5 whitespace-pre-wrap text-sm leading-relaxed text-ink-2">
            {excerpt}
            {job.description && job.description.length > 420 ? "…" : ""}
          </p>
        </div>
      )}

      <div className="mt-5 flex flex-wrap gap-2 border-t border-line pt-4">
        {applyUrl && (
          <a
            href={applyUrl}
            target="_blank"
            rel="noreferrer"
            className="flex items-center gap-1.5 rounded-lg bg-emerald-600 px-4 py-2 text-sm font-medium text-white transition-colors hover:bg-emerald-700"
          >
            <ExternalLink className="h-4 w-4" /> Apply on Original Website
          </a>
        )}
        <button
          type="button"
          onClick={() => onToggleSave && onToggleSave(job)}
          className="flex items-center gap-1.5 rounded-lg border border-line px-4 py-2 text-sm font-medium text-ink-2 transition-colors hover:border-accent hover:text-accent-ink"
        >
          {saved ? (
            <BookmarkCheck className="h-4 w-4 text-accent" />
          ) : (
            <Bookmark className="h-4 w-4" />
          )}
          {saved ? "Saved" : "Save job"}
        </button>
        <Link
          to={`/jobs/${job.id}`}
          onClick={onClose}
          className="rounded-lg border border-line px-4 py-2 text-sm font-medium text-ink-2 transition-colors hover:border-accent hover:text-accent-ink"
        >
          Full details →
        </Link>
      </div>
    </Modal>
  );
}
