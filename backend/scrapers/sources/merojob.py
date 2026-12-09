"""Merojob scraper — sitemap + detail pages (no key, no login).

Permission granted by email from the Merojob team, 2026-12-06:
"we the team of Merojob gives you full permission to scrap from our
website" — recorded in docs/source-permissions.md (sender address
to be confirmed). That email overrides the old "Prohibited" verdict
(the terms ban scraping); the email permission is the arrangement
now. robots.txt is fully open (``User-agent: *``, empty Disallow)
with a sitemap index.

Collection policy: sitemap index (1 request) -> job-post sitemap
(.xml.gz, 1 request) -> detail pages for URLs not already in the
database (2s between requests, at most 20 per run). The search page
is JS-rendered (no job data in the static HTML), so the sitemap is
the only usable index. Detail pages are server-rendered; job data
lives in a schema.org JobPosting JSON-LD block: title, description,
hiringOrganization, jobLocation, datePosted, validThrough,
employmentType. IT filtering uses title + description; listings
whose deadline already passed are skipped.
"""

from __future__ import annotations

import gzip
import json
import re
import xml.etree.ElementTree as ET
from datetime import date
from urllib.parse import urlparse

from bs4 import BeautifulSoup
from django.utils import timezone

from jobs.models import Job
from scrapers import normalizer
from scrapers.base_scraper import BaseScraper
from scrapers.source_registry import register

BASE_URL = "https://merojob.com/"
SITEMAP_INDEX_URL = "https://merojob.com/sitemap.xml"

# "<Role> Job in Nepal - <Company> | merojob"
_TITLE_RE = re.compile(
    r"^(?P<title>.+?)\s+Job in Nepal\s+-\s+(?P<company>.+?)\s*\|\s*merojob\s*$",
    re.IGNORECASE,
)


def _local_name(tag: str) -> str:
    """Element tag without its XML namespace."""
    return tag.rsplit("}", 1)[-1] if "}" in tag else tag


@register("Merojob")
class MerojobScraper(BaseScraper):
    source_name = "Merojob"
    source_type = "public_page"
    base_url = BASE_URL
    collection_method = "Merojob sitemap + detail pages (JobPosting JSON-LD)"
    permission_status = "Authorized"
    attribution = "Job data provided by Merojob"
    attribution_url = "https://merojob.com"

    # HTML pages: slower than APIs, out of politeness.
    request_delay = 2.0
    # Merojob's server is slow to answer (the first live run timed out
    # twice at the default 30s read timeout) — same 60s as JobsNepal.
    read_timeout = 60
    # At most this many detail pages per run (each is one request).
    max_detail_pages = 20

    def __init__(self, source, dry_run: bool = False, max_jobs: int = 100):
        super().__init__(source, dry_run=dry_run)
        self.max_jobs = max_jobs

    def fetch_jobs(self) -> list:
        """Sitemap index -> job sitemap -> new detail pages."""
        # The sitemap may not list every job, so the run is NOT
        # complete — the disappeared-listing sweep must not run.
        self._fetch_complete = False
        index_xml = self._get_text(SITEMAP_INDEX_URL, accept="application/xml")
        job_sitemap_url = self._job_sitemap_url(index_xml)
        if not job_sitemap_url:
            return []
        sitemap_xml = self._fetch_job_sitemap(job_sitemap_url)
        urls = self._detail_urls(sitemap_xml)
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

    def _job_sitemap_url(self, index_xml: str) -> str | None:
        """The job-post sitemap URL from the sitemap index."""
        try:
            root = ET.fromstring(index_xml)
        except ET.ParseError:
            return None
        for element in root.iter():
            if _local_name(element.tag) == "loc" and element.text:
                url = element.text.strip()
                if "job_post" in url:
                    return url
        return None

    def _fetch_job_sitemap(self, url: str) -> str:
        """The job-post sitemap as XML text (it is served gzipped)."""
        response = self._request(url, accept="application/xml")
        raw = response.content
        try:
            raw = gzip.decompress(raw)
        except (gzip.BadGzipFile, EOFError, OSError):
            pass  # already plain XML (server decompressed it)
        return raw.decode("utf-8", errors="replace")

    def _detail_urls(self, sitemap_xml: str) -> list[str]:
        """Detail-page URLs from the job sitemap, newest first.

        The sitemap lists jobs oldest-first (the first entries are
        November postings whose deadlines already passed), so the
        list is reversed: each run starts with the freshest jobs,
        and already-known slugs are skipped without a request.
        """
        try:
            root = ET.fromstring(sitemap_xml)
        except ET.ParseError:
            return []
        urls: list[str] = []
        for element in root.iter():
            if _local_name(element.tag) == "loc" and element.text:
                url = element.text.strip()
                if urlparse(url).netloc.endswith("merojob.com"):
                    urls.append(url)
        urls.reverse()
        return urls

    def _fetch_detail(self, url: str, slug: str) -> dict | None:
        """One detail page -> raw job dict, or None when unparseable.

        Primary source: the schema.org JobPosting JSON-LD block
        (title, description, hiringOrganization, jobLocation,
        datePosted, validThrough, employmentType). Fallback: the
        <title> tag ("<Role> Job in Nepal - <Company> | merojob")
        with the flattened page text as the description.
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
                    or address.get("streetAddress")
                    or ""
                )
            else:
                place = str(address)
            employment = job_ld.get("employmentType") or ""
            if isinstance(employment, list):
                employment = employment[0] if employment else ""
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
                "employment_type": str(employment).lower().replace("_", "-"),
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
            "location": "Nepal",
            "posted_date": None,
            "deadline": None,
            "employment_type": "",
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
        """IT role (title + description) whose deadline has not passed."""
        deadline = detail.get("deadline")
        if isinstance(deadline, date) and deadline < timezone.localdate():
            return False
        return normalizer.is_it_job(detail["title"], detail["description"])

    def parse_job(self, raw: dict) -> dict:
        """One detail dict -> dict of Job fields (unnormalized)."""
        description = raw.get("description") or ""
        return {
            "title": raw.get("title") or "",
            "company_name": raw.get("company_name") or "",
            "description": description,
            "requirements": description,
            "employment_type": raw.get("employment_type") or "",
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
