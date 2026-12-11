"""Remote OK scraper — official public JSON API (no key required).

Verdict in docs/source-inventory.md: Authorized. Terms (embedded in
the API response itself): link back to the Remote OK job URL (with
follow, no nofollow) and mention Remote OK as the source, or access
is suspended. robots.txt: Crawl-delay 1.

Collection policy: the API returns one snapshot of all current
listings (no pagination, no key). One request per run. The first
element is a legal notice, not a job — items without an id and a
position are skipped.

Nepal eligibility: the feed carries NO structured eligibility field
(location is the company's stated place, often a city or empty), so
a job is kept only when its text states no explicit region
restriction (see normalizer.has_region_restriction). US-only,
Europe-only and similar roles are skipped, not stored.
"""

from __future__ import annotations

from scrapers import normalizer
from scrapers.base_scraper import BaseScraper
from scrapers.source_registry import register

API_URL = "https://remoteok.com/api"


@register("Remote OK")
class RemoteOKScraper(BaseScraper):
    source_name = "Remote OK"
    source_type = "official_api"
    base_url = "https://remoteok.com/"
    collection_method = "Remote OK JSON API (single snapshot)"
    permission_status = "Authorized"
    attribution = "Job data provided by Remote OK"
    attribution_url = "https://remoteok.com"

    def __init__(self, source, dry_run: bool = False, max_jobs: int = 100):
        super().__init__(source, dry_run=dry_run)
        self.max_jobs = max_jobs

    def fetch_jobs(self) -> list:
        """One snapshot fetch; keep IT jobs with no region restriction."""
        self._fetch_complete = True
        payload = self._get(API_URL)
        if not isinstance(payload, list):
            return []
        kept: list[dict] = []
        for raw in payload:
            if len(kept) >= self.max_jobs:
                break
            if not isinstance(raw, dict) or not raw.get("id") or not raw.get("position"):
                continue  # legal notice, or a malformed entry
            if self._is_wanted(raw):
                kept.append(raw)
        return kept

    def _is_wanted(self, raw: dict) -> bool:
        """IT role AND no explicit region restriction in its text."""
        title = raw.get("position") or ""
        description = normalizer.plain_text(raw.get("description") or "")
        if normalizer.has_region_restriction(f"{title} {description} {raw.get('location') or ''}"):
            return False
        tags = list(raw.get("tags") or [])
        skills = normalizer.extract_skills(f"{title} {description}")
        return normalizer.is_it_job(
            title, description, source_categories=tags, skills=skills
        )

    def parse_job(self, raw: dict) -> dict:
        """One API job object -> dict of Job fields (unnormalized)."""
        description = normalizer.plain_text(raw.get("description") or "")
        # 0 means "not stated" on this API — never store a 0 salary.
        salary_min = raw.get("salary_min") or None
        salary_max = raw.get("salary_max") or None
        location = (raw.get("location") or "").strip()
        return {
            "title": raw.get("position") or "",
            "company_name": raw.get("company") or "",
            "description": description,
            "requirements": description,
            "employment_type": "",
            "seniority": "",
            "salary_min": salary_min,
            "salary_max": salary_max,
            "salary_currency": "USD" if (salary_min or salary_max) else "",
            "posted_date": raw.get("epoch") or raw.get("date"),
            "deadline": None,  # the API states no deadline
            "application_url": raw.get("apply_url") or None,
            "original_job_url": raw.get("url") or raw.get("apply_url") or None,
            "source_job_id": str(raw.get("id")),
            "location": location or "Remote — Worldwide",
        }
