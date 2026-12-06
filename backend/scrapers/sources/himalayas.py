"""Himalayas scraper — official public JSON API (no key required).

Verdict in docs/source-inventory.md: Authorized. Terms (docs):
- Use the API's ``applicationLink`` for every Apply action.
- Show visible Himalayas credit with a link back to himalayas.app.
- Do NOT pass jobs on to other job boards/aggregators/Google Jobs.
- Job pages are protected against automated traffic — use the API only.
- Browse answers are cached up to 2h; unkeyed requests share one
  public allowance, so this scraper walks at most a few pages per run.

Collection policy for this app: only IT roles the user can apply to —
location restrictions must be empty (worldwide) or include Nepal.
US-only (and other restricted) listings are skipped, not stored.

Endpoint choice: the browse feed is the whole 120k+ remote feed, mostly
non-IT and mostly restricted, so a page walk finds almost nothing
usable. The search endpoint with ``country=NP`` returns only
Nepal-eligible jobs (worldwide jobs are included unless
``exclude_worldwide`` is set) — about 2,300 of them, roughly half IT —
so a short page walk fills a run. Search answers are cached up to 1h.
"""

from __future__ import annotations

from bs4 import BeautifulSoup

from scrapers import normalizer
from scrapers.base_scraper import BaseScraper
from scrapers.source_registry import register

API_BASE = "https://himalayas.app/jobs/api"  # browse + single-job check (Phase 6)
SEARCH_API = "https://himalayas.app/jobs/api/search"

# Country codes seen in locationRestrictions -> display names.
# Unknown codes fall back to the raw code.
_COUNTRY_NAMES = {
    "NP": "Nepal",
    "US": "United States",
    "GB": "United Kingdom",
    "IN": "India",
    "CA": "Canada",
    "AU": "Australia",
    "DE": "Germany",
    "FR": "France",
    "NL": "Netherlands",
    "SG": "Singapore",
    "JP": "Japan",
    "AE": "UAE",
    "BR": "Brazil",
    "MX": "Mexico",
    "PL": "Poland",
    "PT": "Portugal",
    "ES": "Spain",
    "IT": "Italy",
    "SE": "Sweden",
    "NO": "Norway",
    "DK": "Denmark",
    "FI": "Finland",
    "CH": "Switzerland",
    "AT": "Austria",
    "BE": "Belgium",
    "IE": "Ireland",
    "NZ": "New Zealand",
    "ZA": "South Africa",
    "KE": "Kenya",
    "NG": "Nigeria",
    "PH": "Philippines",
    "ID": "Indonesia",
    "MY": "Malaysia",
    "TH": "Thailand",
    "VN": "Vietnam",
    "PK": "Pakistan",
    "BD": "Bangladesh",
    "LK": "Sri Lanka",
    "TR": "Turkey",
    "IL": "Israel",
    "UA": "Ukraine",
    "RO": "Romania",
    "CZ": "Czech Republic",
    "GR": "Greece",
    "HU": "Hungary",
    "AR": "Argentina",
    "CL": "Chile",
    "CO": "Colombia",
    "PE": "Peru",
}


def _plain_text(html: str) -> str:
    """Sanitized HTML description -> plain text, whitespace collapsed."""
    if not html:
        return ""
    soup = BeautifulSoup(html, "html.parser")
    return " ".join(soup.get_text(separator=" ").split())


def _is_nepal_eligible(location_restrictions: list) -> bool:
    """Worldwide (empty list) or Nepal listed -> the user can apply."""
    if not location_restrictions:
        return True
    return any(
        str(code).strip().upper() in ("NP", "NEPAL")
        for code in location_restrictions
    )


def _location_label(location_restrictions: list) -> str:
    """Human-readable location, keeping the restriction visible."""
    if not location_restrictions:
        return "Remote — Worldwide"
    names = [_COUNTRY_NAMES.get(str(c).upper(), str(c)) for c in location_restrictions]
    if any(str(c).strip().upper() in ("NP", "NEPAL") for c in location_restrictions):
        return "Remote — Nepal"
    return "Remote — " + ", ".join(names)


@register("Himalayas")
class HimalayasScraper(BaseScraper):
    source_name = "Himalayas"
    source_type = "official_api"
    base_url = "https://himalayas.app/"
    collection_method = "Himalayas JSON API (search endpoint, country=NP, page walk)"
    permission_status = "Authorized"
    attribution = "Job data provided by Himalayas"
    attribution_url = "https://himalayas.app"

    # The browse endpoint returns at most 20 jobs per request.
    # (Kept for reference; fetch uses the search endpoint instead.)
    page_size = 20

    def __init__(self, source, dry_run: bool = False,
                 max_jobs: int = 100, max_pages: int = 5):
        super().__init__(source, dry_run=dry_run)
        self.max_jobs = max_jobs
        self.max_pages = max_pages

    def fetch_jobs(self) -> list:
        """Walk the search feed (country=NP pages) for IT jobs.

        ``country=NP`` returns Nepal-eligible jobs only (worldwide jobs
        included); each page holds up to 20 jobs. At most ``max_pages``
        requests per run, stopping at ``max_jobs`` kept. Guids are
        de-duplicated within the run in case pages ever overlap.
        """
        kept: list[dict] = []
        seen_guids: set[str] = set()
        # True only when the walk ends because the API ran out of jobs
        # (an empty page) — hitting max_pages/max_jobs means the feed was
        # truncated, so the run is NOT complete (see BaseScraper.collect).
        self._fetch_complete = False
        for page in range(1, self.max_pages + 1):
            payload = self._get(SEARCH_API, params={"country": "NP", "page": page})
            jobs = payload.get("jobs") or []
            if not jobs:
                self._fetch_complete = True
                break
            for raw in jobs:
                if len(kept) >= self.max_jobs:
                    return kept
                guid = raw.get("guid")
                if guid in seen_guids:
                    continue
                seen_guids.add(guid)
                if self._is_wanted(raw):
                    kept.append(raw)
            if len(kept) >= self.max_jobs:
                break
        return kept

    def _is_wanted(self, raw: dict) -> bool:
        """IT role AND Nepal-eligible (worldwide or Nepal listed)."""
        if not _is_nepal_eligible(raw.get("locationRestrictions") or []):
            return False
        title = raw.get("title") or ""
        description = _plain_text(raw.get("description") or "")
        skills = normalizer.extract_skills(f"{title} {description}")
        categories = list(raw.get("categories") or []) + list(
            raw.get("parentCategories") or []
        )
        return normalizer.is_it_job(
            title,
            description,
            source_categories=categories,
            skills=skills,
        )

    def parse_job(self, raw: dict) -> dict:
        """One API job object -> dict of Job fields (unnormalized)."""
        restrictions = raw.get("locationRestrictions") or []
        description = _plain_text(raw.get("description") or "")
        employment_type = raw.get("employmentType") or ""
        if isinstance(employment_type, (list, tuple)):
            # Defensive: the live API returns a string, but a list
            # would break the classifier — take the first value.
            employment_type = next(iter(employment_type), "")
        return {
            "title": raw.get("title") or "",
            "company_name": raw.get("companyName") or "",
            "description": description,
            # The API has no separate requirements field; the full
            # description is where requirements live.
            "requirements": description,
            "employment_type": employment_type,
            # NOTE: the live API returns seniority as a LIST
            # (e.g. ["Junior", "Mid"]); the classifier takes the most
            # junior level from it.
            "seniority": raw.get("seniority") or "",
            "salary_min": raw.get("minSalary"),
            "salary_max": raw.get("maxSalary"),
            # NOTE: salaryPeriod (hourly/monthly/annual) has no model
            # field yet; the numbers are stored exactly as stated.
            "salary_currency": raw.get("currency") or "",
            # NOTE: pubDate is when the job was last updated (per the
            # API docs); it is the best available posted date.
            "posted_date": raw.get("pubDate"),
            "deadline": raw.get("expiryDate"),
            "application_url": raw.get("applicationLink") or None,
            "original_job_url": raw.get("applicationLink") or None,
            # NOTE (verified live): the API's "guid" is the full job-page
            # URL, not an opaque id — it still works as a unique
            # source_job_id, and the Phase 6 open/closed check URL is
            # guid + "/api".
            "source_job_id": raw.get("guid") or None,
            "location": _location_label(restrictions),
        }
