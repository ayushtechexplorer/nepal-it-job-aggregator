"""Duplicate detection, applied in this order before any insert
(docs/architecture.md §4):

1. Exact URL — same canonical ``original_job_url``.
2. Source ID — same ``(source_name, source_job_id)``.
3. Normalized matching — same normalized title + company + location,
   posted date within a few days, difflib ratio >= 0.9 on title+company.
   Never merge on title similarity alone.
4. Cross-source duplicates — same vacancy on another platform: keep the
   primary Job row and append the other source link to
   ``Job.other_source_links``.
"""

from __future__ import annotations

import re
from difflib import SequenceMatcher
from urllib.parse import parse_qsl, urlencode, urlparse, urlunparse

from jobs.models import Job

# Similarity bar for the fuzzy step (conservative on purpose).
FUZZY_RATIO = 0.9
# Posted dates this far apart can still be the same vacancy.
POSTED_DATE_WINDOW_DAYS = 7

_TRACKING_PARAMS = ("utm_source", "utm_medium", "utm_campaign", "utm_term",
                    "utm_content", "fbclid", "gclid")

_COMPANY_SUFFIXES = (
    "pvt. ltd.", "pvt ltd", "private limited", "inc.", "inc", "llc",
    "ltd.", "ltd", "co.", "corp.", "corporation", "company",
)


def canonical_url(url: str | None) -> str | None:
    """Canonical form of a URL for comparison: lowercase scheme/host,
    no fragment, no trailing slash, no tracking params, sorted query."""
    if not url:
        return None
    text = url.strip()
    if not text:
        return None
    try:
        parsed = urlparse(text)
    except ValueError:
        return text
    if parsed.scheme.lower() not in ("http", "https"):
        return text
    query = sorted(
        (k, v) for k, v in parse_qsl(parsed.query, keep_blank_values=True)
        if k.lower() not in _TRACKING_PARAMS
    )
    path = parsed.path.rstrip("/") or "/"
    return urlunparse((
        parsed.scheme.lower(),
        parsed.netloc.lower(),
        path,
        parsed.params,
        urlencode(query),
        "",
    ))


def normalize_company(name: str) -> str:
    """Company name for comparison: lowercased, suffixes stripped."""
    text = " ".join((name or "").split()).lower()
    for suffix in _COMPANY_SUFFIXES:
        text = re.sub(rf"\s+{re.escape(suffix)}\s*$", "", text)
    return text.strip()


def _same_location(a: str, b: str) -> bool:
    return (a or "").strip().lower() == (b or "").strip().lower()


def _dates_close(a, b) -> bool:
    """Posted dates within the window, or True when either is missing."""
    if a is None or b is None:
        return True
    return abs((a - b).days) <= POSTED_DATE_WINDOW_DAYS


def find_duplicate(data: dict, source_name: str) -> tuple[Job | None, str | None]:
    """Find an existing Job that is the same vacancy as ``data``.

    Returns (job, kind) where kind is "url", "source_id" or "fuzzy",
    or (None, None) when there is no duplicate. ``data`` uses Job field
    names and must carry ``original_job_url`` and/or ``source_job_id``.
    """
    url = canonical_url(data.get("original_job_url"))
    if url:
        existing = Job.objects.filter(original_job_url=url).first()
        if existing is None:
            # The stored URL may differ in form; compare canonical forms.
            for job in Job.objects.exclude(original_job_url__isnull=True).exclude(
                original_job_url=""
            ).only("id", "original_job_url"):
                if canonical_url(job.original_job_url) == url:
                    existing = job
                    break
        if existing is not None:
            return existing, "url"

    source_job_id = data.get("source_job_id")
    if source_job_id:
        existing = Job.objects.filter(
            source_name=source_name, source_job_id=source_job_id
        ).first()
        if existing is not None:
            return existing, "source_id"

    title = (data.get("normalized_title") or "").strip()
    company = normalize_company(data.get("company_name"))
    location = data.get("location") or ""
    if title and company:
        candidates = Job.objects.filter(
            normalized_title__iexact=title,
        ).only(
            "id", "normalized_title", "company_name", "location",
            "posted_date", "source_name",
        )
        for job in candidates:
            if normalize_company(job.company_name) != company:
                continue
            if not _same_location(job.location, location):
                continue
            if not _dates_close(job.posted_date, data.get("posted_date")):
                continue
            ratio = SequenceMatcher(
                None, f"{title} {company}",
                f"{job.normalized_title} {normalize_company(job.company_name)}",
            ).ratio()
            if ratio >= FUZZY_RATIO:
                return job, "fuzzy"
    return None, None


def record_cross_source_link(job: Job, data: dict, source_name: str) -> bool:
    """Append another platform's link to a primary Job row.

    Returns True when a new link was added.
    """
    url = canonical_url(data.get("original_job_url"))
    link = {
        "source": source_name,
        "url": url,
        "source_job_id": data.get("source_job_id"),
    }
    existing = job.other_source_links or []
    if any((entry or {}).get("url") == url for entry in existing):
        return False
    job.other_source_links = [*existing, link]
    job.save(update_fields=["other_source_links", "updated_at"])
    return True
