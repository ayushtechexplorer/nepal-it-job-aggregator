"""Remotive scraper — official public JSON API (no key required).

Verdict in docs/source-inventory.md: Authorized. The API's own legal
notice grants access for sharing jobs further, provided the app
links back to the Remotive URL and mentions Remotive as the source.
Do NOT submit Remotive jobs to third-party job sites, and do not use
them to collect signups or email addresses.

Collection policy: software-dev category only, one request per run.
STRICT frequency: the API notice allows max 4 calls per day, so this
scraper's default interval is 360 minutes (see
default_collection_interval). Nepal eligibility is per listing:
``candidate_required_location`` must say "Worldwide" / "Anywhere" or
list Nepal — "Americas, LATAM, Canada, USA timezones" roles are
skipped, not stored. No deadline field exists on this API.
"""

from __future__ import annotations

import re

from scrapers import normalizer
from scrapers.base_scraper import BaseScraper
from scrapers.source_registry import register

API_URL = "https://remotive.com/api/remote-jobs"

_SALARY_RE = re.compile(
    r"\$?\s*([\d,]+(?:\.\d+)?)\s*[kK]?\s*-\s*\$?\s*([\d,]+(?:\.\d+)?)\s*[kK]?"
)


def _parse_salary_text(text: str) -> tuple:
    """Free-text salary ('$57K - $67K') -> (min, max, currency).

    Returns (None, None, "") when the text states no usable range.
    'K' means thousands; a bare number is taken as stated.
    """
    if not text:
        return None, None, ""
    match = _SALARY_RE.search(text)
    if not match:
        return None, None, ""
    try:
        low = float(match.group(1).replace(",", ""))
        high = float(match.group(2).replace(",", ""))
    except ValueError:
        return None, None, ""
    if "k" in match.group(0).lower():
        low *= 1000
        high *= 1000
    currency = "USD" if "$" in text else ""
    return low, high, currency


def _is_nepal_eligible(required_location: str) -> bool:
    """candidate_required_location must confirm worldwide / Nepal."""
    lowered = (required_location or "").strip().lower()
    return (
        "worldwide" in lowered
        or "anywhere" in lowered
        or "nepal" in lowered
    )


@register("Remotive")
class RemotiveScraper(BaseScraper):
    source_name = "Remotive"
    source_type = "official_api"
    base_url = "https://remotive.com/"
    collection_method = "Remotive JSON API (software-dev, 1 call/run)"
    permission_status = "Authorized"
    attribution = "Job data provided by Remotive"
    attribution_url = "https://remotive.com"
    # API terms: max 4 calls per day.
    default_collection_interval = 360

    def __init__(self, source, dry_run: bool = False, max_jobs: int = 100):
        super().__init__(source, dry_run=dry_run)
        self.max_jobs = max_jobs

    def fetch_jobs(self) -> list:
        """One category fetch; keep Nepal-eligible IT jobs."""
        self._fetch_complete = True
        payload = self._get(
            API_URL, params={"category": "software-dev", "limit": 100}
        )
        jobs = payload.get("jobs") or []
        kept: list[dict] = []
        for raw in jobs:
            if len(kept) >= self.max_jobs:
                break
            if self._is_wanted(raw):
                kept.append(raw)
        return kept

    def _is_wanted(self, raw: dict) -> bool:
        """IT role AND required location confirms worldwide / Nepal."""
        if not _is_nepal_eligible(raw.get("candidate_required_location") or ""):
            return False
        title = raw.get("title") or ""
        description = normalizer.plain_text(raw.get("description") or "")
        categories = [raw.get("category")] if raw.get("category") else []
        skills = normalizer.extract_skills(f"{title} {description}")
        return normalizer.is_it_job(
            title, description, source_categories=categories, skills=skills
        )

    def parse_job(self, raw: dict) -> dict:
        """One API job object -> dict of Job fields (unnormalized)."""
        description = normalizer.plain_text(raw.get("description") or "")
        salary_min, salary_max, currency = _parse_salary_text(raw.get("salary") or "")
        employment_type = (raw.get("job_type") or "").replace("_", " ")
        return {
            "title": raw.get("title") or "",
            "company_name": raw.get("company_name") or "",
            "description": description,
            "requirements": description,
            "employment_type": employment_type,
            "seniority": "",
            "salary_min": salary_min,
            "salary_max": salary_max,
            "salary_currency": currency,
            "posted_date": raw.get("publication_date"),
            "deadline": None,  # the API states no deadline
            "application_url": raw.get("url") or None,
            "original_job_url": raw.get("url") or None,
            "source_job_id": str(raw.get("id")) if raw.get("id") is not None else None,
            "location": (raw.get("candidate_required_location") or "").strip()
            or "Remote — Worldwide",
        }
