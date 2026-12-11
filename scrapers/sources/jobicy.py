"""Jobicy scraper — official public JSON API (no key required).

Verdict in docs/source-inventory.md: Authorized. Fair use: clearly
credit Jobicy as the original source and keep apply links pointing
to the original Jobicy URL. Stated limit 30 requests/second per IP;
Jobicy's own examples advise starting a new automated sync no more
than once per hour.

Collection policy: engineering industry only (the API's
``industry=engineering`` filter), cursor-paginated, a few pages per
run. Nepal eligibility is per listing: ``jobGeo`` must say
"Anywhere" / "Worldwide" or list Nepal — "Europe", "Japan, South
Korea" and "Canada, USA" roles are skipped, not stored.
"""

from __future__ import annotations

from scrapers import normalizer
from scrapers.base_scraper import BaseScraper
from scrapers.source_registry import register

API_URL = "https://jobicy.com/api/jobs"


def _is_nepal_eligible(job_geo: str) -> bool:
    """jobGeo must confirm the role is open worldwide / in Nepal."""
    lowered = (job_geo or "").strip().lower()
    return (
        "anywhere" in lowered
        or "worldwide" in lowered
        or "nepal" in lowered
    )


@register("Jobicy")
class JobicyScraper(BaseScraper):
    source_name = "Jobicy"
    source_type = "official_api"
    base_url = "https://jobicy.com/"
    collection_method = "Jobicy JSON API (engineering, cursor pages)"
    permission_status = "Authorized"
    attribution = "Job data provided by Jobicy"
    attribution_url = "https://jobicy.com"

    def __init__(self, source, dry_run: bool = False,
                 max_jobs: int = 100, max_pages: int = 3):
        super().__init__(source, dry_run=dry_run)
        self.max_jobs = max_jobs
        self.max_pages = max_pages

    def fetch_jobs(self) -> list:
        """Walk the engineering feed; keep Nepal-eligible IT jobs."""
        self._fetch_complete = False
        kept: list[dict] = []
        seen_ids: set = set()
        cursor = None
        for _page in range(self.max_pages):
            params = {"count": 100, "industry": "engineering"}
            if cursor:
                params["cursor"] = cursor
            payload = self._get(API_URL, params=params)
            jobs = payload.get("jobs") or []
            if not jobs:
                self._fetch_complete = True
                break
            new_on_page = 0
            for raw in jobs:
                job_id = raw.get("id")
                if job_id in seen_ids:
                    continue
                seen_ids.add(job_id)
                new_on_page += 1
                if len(kept) >= self.max_jobs:
                    return kept
                if self._is_wanted(raw):
                    kept.append(raw)
            if not new_on_page:
                # The cursor was ignored and the same page came back.
                break
            cursor = payload.get("nextCursor")
            if not payload.get("hasMore") or not cursor:
                self._fetch_complete = True
                break
        return kept

    def _is_wanted(self, raw: dict) -> bool:
        """IT role AND jobGeo confirms Nepal / worldwide eligibility."""
        if not _is_nepal_eligible(raw.get("jobGeo") or ""):
            return False
        title = raw.get("jobTitle") or ""
        description = normalizer.plain_text(raw.get("jobDescription") or "")
        categories = list(raw.get("jobIndustry") or [])
        skills = normalizer.extract_skills(f"{title} {description}")
        return normalizer.is_it_job(
            title, description, source_categories=categories, skills=skills
        )

    def parse_job(self, raw: dict) -> dict:
        """One API job object -> dict of Job fields (unnormalized)."""
        description = normalizer.plain_text(raw.get("jobDescription") or "")
        job_types = raw.get("jobType") or []
        employment_type = job_types[0] if job_types else ""
        return {
            "title": raw.get("jobTitle") or "",
            "company_name": raw.get("companyName") or "",
            "description": description,
            "requirements": description,
            "employment_type": employment_type,
            "seniority": raw.get("jobLevel") or "",
            "salary_min": raw.get("salaryMin"),
            "salary_max": raw.get("salaryMax"),
            "salary_currency": raw.get("salaryCurrency") or "",
            "posted_date": raw.get("pubDate"),
            "deadline": raw.get("expiryDate"),
            "application_url": raw.get("url") or None,
            "original_job_url": raw.get("url") or None,
            "source_job_id": str(raw.get("id")) if raw.get("id") is not None else None,
            "location": (raw.get("jobGeo") or "").strip() or "Remote — Worldwide",
        }
