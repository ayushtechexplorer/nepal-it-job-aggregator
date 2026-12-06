"""InternSathi scraper — public sitemap + detail pages (no key, no login).

Re-verified live 2026-12-06. robots.txt ALLOWS the sitemap and
detail pages (``Allow: /``) but explicitly DISALLOWS the main
listing (``/all-opportunities``) and the internal API (``/api/``).
This scraper NEVER touches those two paths: it reads the sitemap
for detail-page URLs and fetches only detail pages. Category pages
are also allowed, but their listings are JavaScript-rendered (no
job data in the static HTML), so the sitemap is the only usable
index. No terms-of-use page exists to grant or forbid anything
further — the permission-request email in
docs/permission-request-internsathi.md should still be sent to make
the arrangement formal.

Collection policy: sitemap (1 request) -> detail pages for URLs not
already in the database (2s between requests, at most 20 per run).
Detail pages are Next.js pages. Their job data lives in a
schema.org JobPosting JSON-LD block: title, description (HTML),
hiringOrganization, jobLocation, datePosted and validThrough. The
"Additional Details" labels a browser shows are NOT in the static
HTML, so they cannot be scraped. IT filtering uses title +
description.
"""

from __future__ import annotations

import json
import re
import xml.etree.ElementTree as ET
from urllib.parse import urlparse

from bs4 import BeautifulSoup

from jobs.models import Job
from scrapers import normalizer
from scrapers.base_scraper import BaseScraper
from scrapers.source_registry import register

BASE_URL = "https://internsathi.com/"
SITEMAP_URL = "https://internsathi.com/sitemap.xml"

# "<Role> at <Company> in <Location> | InternSathi"
_TITLE_RE = re.compile(
    r"^(?P<title>.+?)\s+at\s+(?P<company>.+?)\s+in\s+(?P<location>.+?)"
    r"(?:\s*\|\s*InternSathi)?\s*$",
    re.IGNORECASE,
)


def _local_name(tag: str) -> str:
    """Element tag without its XML namespace."""
    return tag.rsplit("}", 1)[-1] if "}" in tag else tag


def _is_detail_url(url: str) -> bool:
    """A sitemap URL that points at one internship, not a category.

    Categories are short slugs ("digital-marketing", "recruitment");
    detail slugs carry the role, level, type and location
    ("digital-marketing-intern-entrylevel-fulltime-onsite-10").
    """
    path = urlparse(url).path
    if not path.startswith("/internships/"):
        return False
    slug = path.rstrip("/").rsplit("/", 1)[-1]
    return len(slug.split("-")) >= 3


@register("InternSathi")
class InternSathiScraper(BaseScraper):
    source_name = "InternSathi"
    source_type = "public_page"
    base_url = BASE_URL
    collection_method = "InternSathi sitemap + detail pages (no /all-opportunities, no /api/)"
    permission_status = "Public access permitted"
    attribution = "Job data provided by InternSathi"
    attribution_url = "https://internsathi.com"

    # HTML pages: slower than APIs, out of politeness.
    request_delay = 2.0
    # At most this many detail pages per run (each is one request).
    max_detail_pages = 20

    def __init__(self, source, dry_run: bool = False, max_jobs: int = 100):
        super().__init__(source, dry_run=dry_run)
        self.max_jobs = max_jobs

    def fetch_jobs(self) -> list:
        """Sitemap -> new detail URLs -> detail pages."""
        # The sitemap may not list every internship, so the run is NOT
        # complete — the disappeared-listing sweep must not run.
        self._fetch_complete = False
        sitemap = self._get_text(SITEMAP_URL, accept="application/xml")
        urls = self._detail_urls(sitemap)
        known = set(
            Job.objects.filter(source_name=self.source_name).values_list(
                "source_job_id", flat=True
            )
        )
        kept: list[dict] = []
        fetched = 0
        for url in urls:
            if len(kept) >= self.max_jobs or fetched >= self.max_detail_pages:
                break
            slug = url.rstrip("/").rsplit("/", 1)[-1]
            if slug in known:
                continue
            fetched += 1
            detail = self._fetch_detail(url, slug)
            if detail is not None and self._is_wanted(detail):
                kept.append(detail)
        return kept

    def _detail_urls(self, sitemap_xml: str) -> list[str]:
        """Detail-page URLs from the sitemap, in listed order."""
        try:
            root = ET.fromstring(sitemap_xml)
        except ET.ParseError:
            return []
        urls: list[str] = []
        for element in root.iter():
            if _local_name(element.tag) == "loc" and element.text:
                url = element.text.strip()
                if _is_detail_url(url):
                    urls.append(url)
        return urls

    def _fetch_detail(self, url: str, slug: str) -> dict | None:
        """One detail page -> raw job dict, or None when unparseable.

        Primary source: the schema.org JobPosting JSON-LD block
        (title, description, hiringOrganization, jobLocation,
        datePosted, validThrough). Fallback: the <title> tag
        ("<Role> at <Company> in <Location> | InternSathi") with the
        flattened page text as the description.
        """
        html = self._get_text(url)
        soup = BeautifulSoup(html, "html.parser")
        job_ld = self._job_posting_ld(soup)
        if job_ld:
            hiring = job_ld.get("hiringOrganization") or {}
            location = job_ld.get("jobLocation") or {}
            address = location.get("address") or {}
            if isinstance(address, dict):
                place = (
                    address.get("addressLocality")
                    or address.get("addressRegion")
                    or ""
                )
            else:
                place = str(address)
            return {
                "title": (job_ld.get("title") or "").strip(),
                "company_name": (
                    hiring.get("name") if isinstance(hiring, dict) else ""
                ) or "",
                "description": normalizer.plain_text(
                    job_ld.get("description") or ""
                ),
                "location": place.strip() or "Nepal",
                "posted_date": normalizer.parse_date(job_ld.get("datePosted")),
                "deadline": normalizer.parse_date(job_ld.get("validThrough")),
                "original_job_url": url,
                "source_job_id": slug,
            }
        # No JobPosting block: fall back to the <title> tag.
        title_text = ""
        if soup.title and soup.title.string:
            title_text = soup.title.string.strip()
        if not title_text:
            heading = soup.find("h1")
            title_text = heading.get_text(" ", strip=True) if heading else ""
        title_match = _TITLE_RE.match(title_text)
        if not title_match:
            return None
        description = normalizer.plain_text(html)
        return {
            "title": title_match.group("title").strip(),
            "company_name": title_match.group("company").strip(),
            "description": description.strip(),
            "location": title_match.group("location").strip(),
            "posted_date": None,
            "deadline": None,
            "original_job_url": url,
            "source_job_id": slug,
        }

    @staticmethod
    def _job_posting_ld(soup: BeautifulSoup) -> dict | None:
        """The JobPosting block from the page's JSON-LD scripts."""
        for script in soup.find_all("script", type="application/ld+json"):
            if not script.string:
                continue
            try:
                data = json.loads(script.string)
            except (json.JSONDecodeError, TypeError):
                continue
            blocks = data if isinstance(data, list) else [data]
            for block in blocks:
                if isinstance(block, dict) and block.get("@type") == "JobPosting":
                    return block
        return None

    def _is_wanted(self, detail: dict) -> bool:
        """IT role (title + description)."""
        return normalizer.is_it_job(
            detail["title"], detail["description"]
        )

    def parse_job(self, raw: dict) -> dict:
        """One detail dict -> dict of Job fields (unnormalized)."""
        description = raw.get("description") or ""
        return {
            "title": raw.get("title") or "",
            "company_name": raw.get("company_name") or "",
            "description": description,
            "requirements": description,
            "employment_type": "",
            "seniority": "Internship",
            "salary_min": None,
            "salary_max": None,
            "salary_currency": "",
            "posted_date": raw.get("posted_date"),
            "deadline": raw.get("deadline"),  # validThrough in the JSON-LD
            "application_url": raw.get("original_job_url") or None,
            "original_job_url": raw.get("original_job_url") or None,
            "source_job_id": raw.get("source_job_id"),
            "location": raw.get("location") or "Nepal",
        }
