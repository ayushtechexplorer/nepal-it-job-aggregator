"""Working Nomads scraper — undocumented public JSON endpoint.

Verdict in docs/source-inventory.md: Public access permitted.
robots.txt allows all crawling; no terms page bans automated access.
The endpoint (``/api/exposed_jobs/``) is undocumented — it is the
feed the site's own widget/RSS readers use — and was verified live
first-hand on 2026-12-06. If it ever disappears, this scraper fails
loudly (logged) instead of guessing another URL.

Collection policy: one request per run returns the whole exposed
feed. Nepal eligibility is per listing: ``location`` must say
"Anywhere" / "Worldwide" or list Nepal — a location like "Europe,
LATAM, APAC, the U.S., Canada" (Nepal not in the role's eligible
countries) is skipped, not stored. The description is also checked
for explicit region restrictions.
"""

from __future__ import annotations

import re

from scrapers import normalizer
from scrapers.base_scraper import BaseScraper
from scrapers.source_registry import register

API_URL = "https://www.workingnomads.com/api/exposed_jobs/"

_JOB_ID_RE = re.compile(r"/job/go/(\d+)/?")


def _is_nepal_eligible(location: str, description: str) -> bool:
    """location must confirm worldwide / Nepal; no restriction text."""
    if normalizer.has_region_restriction(description):
        return False
    lowered = (location or "").strip().lower()
    if not lowered:
        return True  # no restriction stated
    return (
        "anywhere" in lowered
        or "worldwide" in lowered
        or "nepal" in lowered
    )


@register("Working Nomads")
class WorkingNomadsScraper(BaseScraper):
    source_name = "Working Nomads"
    source_type = "official_api"
    base_url = "https://www.workingnomads.com/"
    collection_method = "Working Nomads exposed JSON feed (one snapshot)"
    permission_status = "Public access permitted"
    attribution = "Job data provided by Working Nomads"
    attribution_url = "https://www.workingnomads.com"

    def __init__(self, source, dry_run: bool = False, max_jobs: int = 100):
        super().__init__(source, dry_run=dry_run)
        self.max_jobs = max_jobs

    def fetch_jobs(self) -> list:
        """One snapshot fetch; keep Nepal-eligible IT jobs."""
        self._fetch_complete = True
        payload = self._get(API_URL)
        if not isinstance(payload, list):
            return []
        kept: list[dict] = []
        for raw in payload:
            if len(kept) >= self.max_jobs:
                break
            if not isinstance(raw, dict) or not raw.get("title"):
                continue
            if self._is_wanted(raw):
                kept.append(raw)
        return kept

    def _is_wanted(self, raw: dict) -> bool:
        """IT role AND location confirms worldwide / Nepal."""
        title = raw.get("title") or ""
        description = normalizer.plain_text(raw.get("description") or "")
        if not _is_nepal_eligible(raw.get("location") or "", description):
            return False
        categories = [raw.get("category_name")] if raw.get("category_name") else []
        skills = normalizer.extract_skills(f"{title} {description}")
        return normalizer.is_it_job(
            title, description, source_categories=categories, skills=skills
        )

    def parse_job(self, raw: dict) -> dict:
        """One feed job object -> dict of Job fields (unnormalized)."""
        description = normalizer.plain_text(raw.get("description") or "")
        url = raw.get("url") or ""
        match = _JOB_ID_RE.search(url)
        job_id = match.group(1) if match else None
        return {
            "title": raw.get("title") or "",
            "company_name": raw.get("company_name") or "",
            "description": description,
            "requirements": description,
            "employment_type": "",
            "seniority": "",
            "salary_min": None,
            "salary_max": None,
            "salary_currency": "",
            "posted_date": raw.get("pub_date"),
            "deadline": None,  # the feed states no deadline
            "application_url": url or None,
            "original_job_url": url or None,
            "source_job_id": job_id,
            "location": (raw.get("location") or "").strip() or "Remote — Worldwide",
        }
