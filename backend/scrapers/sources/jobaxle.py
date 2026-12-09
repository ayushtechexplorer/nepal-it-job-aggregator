"""JobAxle scraper — flat sitemap + detail pages (no key, no login).

Permission granted by the JobAxle team, 2026-12-07, shown by the
user as a screenshot of the message: "Hello Ayush. We the team
member of JobAxle give you full permission to scrap from our
website. Have a great coding time." — recorded in
docs/source-permissions.md (sender address to be confirmed: the
screenshot is cropped and shows only "to me"). robots.txt allows
/jobs/ (and /search/, /) and disallows /axletech/, /admin/, /auth/;
the terms page has no scraping/crawl/automation ban in the text
fetched 2026-12-07. Verdict: Authorized.

Collection policy: flat sitemap (1 request, ~7,748 job URLs on
2026-12-07) -> detail pages for URLs not already in the database
(2s between requests, at most 20 per run, newest lastmod first).
Detail pages are Next.js, server-rendered; job data lives in a
schema.org JobPosting JSON-LD block: title, description,
hiringOrganization, jobLocation, datePosted, validThrough,
employmentType. The description in that block is short (the live
Senior QA Engineer block is one truncated sentence). baseSalary is
the string "negotiable", so no salary is ever recorded. IT
filtering uses title + description; listings whose deadline already
passed are skipped.
"""

from __future__ import annotations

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

BASE_URL = "https://jobaxle.com/"
SITEMAP_URL = "https://jobaxle.com/sitemap.xml"

# "<Role> Job In Nepal - <Company> | Jobaxle.com"
_TITLE_RE = re.compile(
    r"^(?P<title>.+?)\s+Job In Nepal\s+-\s+(?P<company>.+?)\s*\|\s*Jobaxle\.com\s*$",
    re.IGNORECASE,
)


def _local_name(tag: str) -> str:
    """Element tag without its XML namespace."""
    return tag.rsplit("}", 1)[-1] if "}" in tag else tag


@register("JobAxle")
class JobAxleScraper(BaseScraper):
    source_name = "JobAxle"
    source_type = "public_page"
    base_url = BASE_URL
    collection_method = "JobAxle sitemap + detail pages (JobPosting JSON-LD)"
    permission_status = "Authorized"
    attribution = "Job data provided by JobAxle"
    attribution_url = "https://jobaxle.com"

    # HTML pages: slower than APIs, out of politeness.
    request_delay = 2.0
    # Same 60s as the other Nepali portals — their servers are slow.
    read_timeout = 60
    # At most this many detail pages per run (each is one request).
    max_detail_pages = 20

    def __init__(self, source, dry_run: bool = False, max_jobs: int = 100):
        super().__init__(source, dry_run=dry_run)
        self.max_jobs = max_jobs

    def fetch_jobs(self) -> list:
        """Flat sitemap -> new detail pages, newest first."""
        # The sitemap may not list every job, and a run only walks
        # the newest 20 detail pages, so the run is NOT complete —
        # the disappeared-listing sweep must not run.
        self._fetch_complete = False
        sitemap_xml = self._get_text(SITEMAP_URL, accept="application/xml")
        entries = self._detail_entries(sitemap_xml)
        known = set(
            Job.objects.filter(source_name=self.source_name).values_list(
                "source_job_id", flat=True
            )
        )
        kept: list[dict] = []
        fetched = 0
        seen: set[str] = set()
        for url, _lastmod in entries:
            if len(kept) >= self.max_jobs or fetched >= self.max_detail_pages:
                break
            slug = url.rstrip("/").rsplit("/", 1)[-1]
            # The live sitemap lists a slug twice when its lastmod
            # changes; never fetch the same slug twice in one run.
            if slug in known or slug in seen:
                continue
            seen.add(slug)
            fetched += 1
            detail = self._fetch_detail(url, slug)
            if detail is not None and self._is_wanted(detail):
                kept.append(detail)
        return kept

    def _detail_entries(self, sitemap_xml: str) -> list[tuple[str, str]]:
        """(Detail URL, lastmod) pairs from the flat sitemap, newest first.

        Only /jobs/ URLs on jobaxle.com count — the sitemap also
        lists /about, /contact and /job_category/ pages. Entries
        without a lastmod sort last.
        """
        try:
            root = ET.fromstring(sitemap_xml)
        except ET.ParseError:
            return []
        entries: list[tuple[str, str]] = []
        for url_element in root.iter():
            if _local_name(url_element.tag) != "url":
                continue
            loc = None
            lastmod = ""
            for child in url_element:
                name = _local_name(child.tag)
                if name == "loc" and child.text:
                    loc = child.text.strip()
                elif name == "lastmod" and child.text:
                    lastmod = child.text.strip()
            if not loc:
                continue
            parsed = urlparse(loc)
            if not parsed.netloc.endswith("jobaxle.com"):
                continue
            if not parsed.path.startswith("/jobs/"):
                continue
            entries.append((loc, lastmod))
        # Newest first; ISO lastmod strings sort chronologically.
        entries.sort(key=lambda item: item[1], reverse=True)
        return entries

    def _fetch_detail(self, url: str, slug: str) -> dict | None:
        """One detail page -> raw job dict, or None when unparseable.

        Primary source: the schema.org JobPosting JSON-LD block
        (title, description, hiringOrganization, jobLocation,
        datePosted, validThrough, employmentType). Fallback: the
        <title> tag ("<Role> Job In Nepal - <Company> | Jobaxle.com")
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
                )
                or "",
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
            # baseSalary in the JSON-LD is the string "negotiable" —
            # no usable figure, so no salary is ever recorded.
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
