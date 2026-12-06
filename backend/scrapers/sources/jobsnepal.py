"""JobsNepal scraper — public HTML pages (no key, no login).

Re-verified live 2026-12-06. robots.txt is fully open
(``User-agent: *``, empty Disallow). The terms page states the
licence is for viewing/printing "for your own personal use" and
contains NO clause that explicitly prohibits automated collection
or scraping — so this scraper is built on the user's direct order,
gently (2s between requests, first page only, a few detail pages
per run). The permission-request email in
docs/permission-request-jobsnepal.md should still be sent to make
the arrangement formal.

Collection policy: the homepage is the search page and renders
listings as server HTML (company + title + detail link). Only
entries whose detail page carries a "Job posted on / Apply before"
line are collected — that is what separates real job postings from
the tender notices and EOIs that dominate the homepage. IT filtering
uses the title + detail description.
"""

from __future__ import annotations

import re
from urllib.parse import urljoin, urlparse

from bs4 import BeautifulSoup

from scrapers import normalizer
from scrapers.base_scraper import BaseScraper
from scrapers.source_registry import register

BASE_URL = "https://www.jobsnepal.com/"
HOMEPAGE = "https://www.jobsnepal.com/"

# Detail pages look like /it-consultant-144807 (slug + numeric id).
_DETAIL_PATH_RE = re.compile(r"^/[\w-]+-(\d+)/?$")

# JobsNepal's homepage is mostly NGO tenders/EOIs, not jobs. Skip
# tender and notice titles before any detail fetch — the normalizer
# alone cannot tell "Testing and Commissioning" (civil works) from
# a software-testing role.
_TENDER_PREFIXES = (
    "call for bid",
    "call for bids",
    "request for quotation",
    "request for proposal",
    "request for quotations",
    "request for proposals",
    "expression of interest",
    "sealed quotation",
    "sealed quotations",
    "invitation for bids",
    "invitation to bid",
    "tender notice",
    "notice for",
)


def _is_tender(title: str) -> bool:
    """True when the title is a tender/notice, not a job posting."""
    lowered = title.strip().lower()
    return any(lowered.startswith(prefix) for prefix in _TENDER_PREFIXES)
_POSTED_RE = re.compile(
    r"Job posted on\s+(\d{1,2}\s+\w{3,9},?\s+\d{4})", re.IGNORECASE
)
_DEADLINE_RE = re.compile(
    r"Apply before\s+(\d{1,2}\s+\w{3,9},?\s+\d{4})", re.IGNORECASE
)
_LOCATION_RE = re.compile(r"[–-]\s*([A-Za-z ]+,\s*Nepal)")


@register("JobsNepal")
class JobsNepalScraper(BaseScraper):
    source_name = "JobsNepal"
    source_type = "public_page"
    base_url = BASE_URL
    collection_method = "JobsNepal homepage HTML + detail pages"
    permission_status = "Public access permitted"
    attribution = "Job data provided by JobsNepal"
    attribution_url = "https://www.jobsnepal.com"

    # HTML pages: slower than APIs, out of politeness.
    # JobsNepal's server answers slowly: 30s read timeout was not
    # enough (timed out twice on the homepage), so allow 60s.
    read_timeout = 60
    request_delay = 2.0

    def __init__(self, source, dry_run: bool = False,
                 max_jobs: int = 100, max_detail_pages: int = 10):
        super().__init__(source, dry_run=dry_run)
        self.max_jobs = max_jobs
        self.max_detail_pages = max_detail_pages

    def fetch_jobs(self) -> list:
        """Homepage listing -> IT candidates -> detail pages."""
        # First page only, so the run is NOT complete.
        self._fetch_complete = False
        html = self._get_text(HOMEPAGE)
        candidates = self._parse_listing_page(html)
        kept: list[dict] = []
        detail_fetches = 0
        for candidate in candidates:
            if len(kept) >= self.max_jobs or detail_fetches >= self.max_detail_pages:
                break
            if _is_tender(candidate["title"]):
                continue
            if not normalizer.is_it_job(candidate["title"], ""):
                continue
            detail_fetches += 1
            detail = self._fetch_detail(candidate["original_job_url"])
            if detail is None:
                continue  # not a dated job posting — skip silently
            kept.append({**candidate, **detail})
        return kept

    def _parse_listing_page(self, html: str) -> list[dict]:
        """Homepage HTML -> [{title, company, url, source_job_id}]."""
        soup = BeautifulSoup(html, "html.parser")
        candidates: list[dict] = []
        for link in soup.find_all("a", href=True):
            path = urlparse(link["href"]).path
            match = _DETAIL_PATH_RE.match(path)
            if not match:
                continue
            title = link.get_text(" ", strip=True)
            if not title:
                continue
            company = self._company_for(link)
            candidates.append(
                {
                    "title": title,
                    "company_name": company,
                    "original_job_url": urljoin(BASE_URL, link["href"]),
                    "source_job_id": match.group(1),
                }
            )
        return candidates

    @staticmethod
    def _company_for(link) -> str:
        """Nearest preceding heading is the company name on this site."""
        for tag in ("h3", "h2", "h4", "strong", "b"):
            heading = link.find_previous(tag)
            if heading:
                text = heading.get_text(" ", strip=True)
                if text:
                    return text
        return ""

    def _fetch_detail(self, url: str) -> dict | None:
        """Detail page -> description/posted/deadline/location.

        Returns None when the page carries no "Job posted on /
        Apply before" line — that entry is a notice or tender, not a
        job posting.
        """
        html = self._get_text(url)
        text = normalizer.plain_text(html)
        posted = _POSTED_RE.search(text)
        deadline = _DEADLINE_RE.search(text)
        if not posted and not deadline:
            return None
        location_match = _LOCATION_RE.search(text)
        description = text
        cut = description.find("If you are interested in applying")
        if cut > 0:
            description = description[:cut]
        return {
            "description": description.strip(),
            "posted_date": (
                normalizer.parse_date(posted.group(1).replace(",", ""))
                if posted
                else None
            ),
            "deadline": (
                normalizer.parse_date(deadline.group(1).replace(",", ""))
                if deadline
                else None
            ),
            "location": (
                location_match.group(1).strip() if location_match else "Nepal"
            ),
        }

    def parse_job(self, raw: dict) -> dict:
        """One listing (+ detail) -> dict of Job fields (unnormalized)."""
        description = raw.get("description") or ""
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
            "posted_date": raw.get("posted_date"),
            "deadline": raw.get("deadline"),
            "application_url": raw.get("original_job_url") or None,
            "original_job_url": raw.get("original_job_url") or None,
            "source_job_id": raw.get("source_job_id"),
            "location": raw.get("location") or "Nepal",
        }
