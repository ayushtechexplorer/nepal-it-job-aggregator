"""Mero Rojgari scraper — sitemap index + job sitemaps + detail pages
(no key, no login).

Permission granted by the Mero Rojgari team, 2026-12-07, shown by the
user as a screenshot of the message (subject "Permission", sender
display name "Mero Rojgari", 12:44): "We the merrojgari team give you
full permission to scrap from our website with permission . Thank you
for taking our response ayush" — recorded in
docs/source-permissions.md (sender email address to be confirmed:
the screenshot shows only the display name "Mero Rojgari", no email
address). robots.txt is permissive for the job pages
(``User-agent: *``, ``Allow: /``, ``Disallow: /wp-admin/`` and
``/wp-content/uploads/wpforms/``) and lists the sitemap index; no
scraping ban was found. Verdict: Authorized.

Collection policy: sitemap index (1 request) -> the two
job_listing sitemaps (2 requests, 245 job URLs on 2026-12-07) ->
detail pages for IT-looking URLs not already in the database (2s
between requests, at most 20 per run, newest lastmod first). The
site is a WordPress (WP Job Manager) general job board — government,
NGO/INGO, banks, private sector — so the IT filter is essential:
most listings are teachers, drivers, health workers and bank staff.
Detail pages are server-rendered; job data lives in a schema.org
JobPosting JSON-LD block: title, description, hiringOrganization,
jobLocation, datePosted, validThrough, employmentType (a list, e.g.
["FULL_TIME"]). The description states no salary figure ("Salary:
As per company policy"), so no salary is ever recorded. IT
filtering uses title + description; listings whose deadline already
passed are skipped. A multi-role bundle title (two or more commas,
i.e. three or more roles) whose description is near-empty (under 50
characters, e.g. the District Hospital Bajura bundle whose whole
description was "Tagged as: Bajura") is also skipped: its title alone
("... Program Manager, Staff Nurse, Radiographer") would pass the IT
check on the "Program Manager" words, but nothing in its own wording
shows it is an IT job, so it cannot be verified as one. A single-role
title with a short description is NOT skipped on this rule.

Slug pre-filter (KumariJob precedent): a detail page is fetched only
when its slug looks IT — ``normalizer.is_it_job`` on the slug text,
or a standalone IT token in the slug ("it", "software", "computer",
"system", "application", "data", ...). Without it, the 20-page
budget would be eaten every run by the newest non-IT postings and
the IT jobs buried below them (e.g. the 2026-12-02 IT Officer) would
never be reached. Recall trade-off, as with KumariJob: an IT job
whose slug carries no IT word is never fetched. The full
title+description check still runs on every fetched page, so the
pre-filter can only skip fetches, never admit a non-IT job.
"""

from __future__ import annotations

import json
import re
import xml.etree.ElementTree as ET
from html import unescape
from datetime import date
from urllib.parse import urlparse

from bs4 import BeautifulSoup
from django.utils import timezone

from jobs.models import Job
from scrapers import normalizer
from scrapers.base_scraper import BaseScraper
from scrapers.source_registry import register

BASE_URL = "https://merorojgari.com/"
SITEMAP_INDEX_URL = "https://merorojgari.com/sitemap_index.xml"

# "<Role> | Latest Jobs in Nepal: Top Vacancies and Careers | Merorojgari"
_TITLE_RE = re.compile(
    r"^(?P<title>.+?)\s*\|\s*Latest Jobs in Nepal.*$",
    re.IGNORECASE,
)
# Standalone slug tokens that mark a listing as worth fetching even
# when the phrase-based IT check on the slug text misses it — e.g.
# "it-technician", "it-assistant" and "it-manager" carry no phrase
# the classifier knows, but the bare "it" token is unambiguous in a
# hyphen-separated slug ("benefit" is one token, never "it").
# Deliberately NOT included: "engineer" (site/mining/industrial
# engineers), "analyst" (actuarial analysts), "support" (health
# support staff), "digital" (digital marketing) — too noisy.
_IT_SLUG_TOKENS = frozenset(
    {
        "it",
        "software",
        "developer",
        "programmer",
        "data",
        "database",
        "web",
        "mobile",
        "android",
        "ios",
        "flutter",
        "react",
        "python",
        "java",
        "php",
        "laravel",
        "devops",
        "cloud",
        "network",
        "cyber",
        "system",
        "computer",
        "application",
        "qa",
        "tester",
        "testing",
        "design",
        "game",
        "unity",
        "ai",
        "administrator",
    }
)
# Employment-type labels as shown in the page's .job-type elements.
_KNOWN_EMPLOYMENT_TYPES = (
    "full time",
    "full-time",
    "part time",
    "part-time",
    "contract",
    "freelance",
    "temporary",
    "internship",
    "intern",
)


def _local_name(tag: str) -> str:
    """Element tag without its XML namespace."""
    return tag.rsplit("}", 1)[-1] if "}" in tag else tag


@register("Mero Rojgari")
class MeroRojgariScraper(BaseScraper):
    source_name = "Mero Rojgari"
    source_type = "public_page"
    base_url = BASE_URL
    collection_method = "Mero Rojgari sitemap + detail pages (JobPosting JSON-LD)"
    permission_status = "Authorized"
    attribution = "Job data provided by Mero Rojgari"
    attribution_url = "https://merorojgari.com"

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
        """Sitemap index -> job sitemaps -> new IT-looking detail pages."""
        # A run only walks the newest 20 IT-looking detail pages, so
        # the run is NOT complete — the disappeared-listing sweep
        # must not run.
        self._fetch_complete = False
        index_xml = self._get_text(SITEMAP_INDEX_URL, accept="application/xml")
        job_sitemap_urls = self._job_sitemap_urls(index_xml)
        if not job_sitemap_urls:
            return []
        entries: list[tuple[str, str]] = []
        for sitemap_url in job_sitemap_urls:
            entries.extend(self._detail_entries(self._get_text(sitemap_url, accept="application/xml")))
        # Newest first; ISO lastmod strings sort chronologically.
        entries.sort(key=lambda item: item[1], reverse=True)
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
            if slug in known or slug in seen:
                continue
            seen.add(slug)
            # Skip non-IT slugs without spending a request (see the
            # module docstring for the trade-off).
            if not self._looks_it(url):
                continue
            fetched += 1
            detail = self._fetch_detail(url, slug)
            if detail is not None and self._is_wanted(detail):
                kept.append(detail)
        return kept

    @staticmethod
    def _job_sitemap_urls(index_xml: str) -> list[str]:
        """The job_listing sitemap URLs from the sitemap index.

        Only ``job_listing-sitemap*.xml`` counts — the index also
        lists post, page, category, employer-profile, location and
        tag sitemaps, which are never job listings.
        """
        try:
            root = ET.fromstring(index_xml)
        except ET.ParseError:
            return []
        urls: list[str] = []
        for element in root.iter():
            if _local_name(element.tag) == "loc" and element.text:
                url = element.text.strip()
                if "job_listing-sitemap" in url:
                    urls.append(url)
        return urls

    @staticmethod
    def _detail_entries(sitemap_xml: str) -> list[tuple[str, str]]:
        """(Detail URL, lastmod) pairs from one job sitemap, newest first."""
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
            if not parsed.netloc.endswith("merorojgari.com"):
                continue
            if not parsed.path.startswith("/job/"):
                continue
            entries.append((loc, lastmod))
        # Newest first; ISO lastmod strings sort chronologically.
        entries.sort(key=lambda item: item[1], reverse=True)
        return entries

    @staticmethod
    def _looks_it(url: str) -> bool:
        """True when the URL slug reads like an IT listing.

        The slug is the job title (employer + locations + roles):
        "golchha-group-nawalparasi-full-time-it-officer" -> "it
        officer". Either the phrase-based IT check on the slug text
        or a standalone IT token in the slug passes it. The full
        check (title + description) still runs on the fetched page.
        """
        slug = url.rstrip("/").rsplit("/", 1)[-1]
        title = slug.replace("-", " ")
        if normalizer.is_it_job(title, ""):
            return True
        return bool(set(slug.split("-")) & _IT_SLUG_TOKENS)

    def _fetch_detail(self, url: str, slug: str) -> dict | None:
        """One detail page -> raw job dict, or None when unparseable.

        Primary source: the schema.org JobPosting JSON-LD block
        (title, description, hiringOrganization, jobLocation,
        datePosted, validThrough, employmentType). Fallback: the
        <h1> title, the .company_header company name, the
        .job_description text and the "Closes: ..." deadline line.
        """
        html = self._get_text(url)
        soup = BeautifulSoup(html, "html.parser")
        job_ld = self._job_posting_ld(soup)
        if job_ld:
            hiring = job_ld.get("hiringOrganization") or {}
            # Multi-location postings list several Places; the first
            # one is the primary location (the Application Specialist
            # page lists Kathmandu, Bharatpur and Biratnagar).
            if isinstance(hiring, list):
                hiring = hiring[0] if hiring else {}
            location = job_ld.get("jobLocation") or {}
            if isinstance(location, list):
                location = location[0] if location else {}
            address = location.get("address") or {}
            if isinstance(address, list):
                address = address[0] if address else {}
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
                # The site HTML-encodes "&" inside the JSON-LD strings
                # ("Digital Marketing &#038; Growth Executive") —
                # unescape so titles and companies are stored clean.
                "title": unescape((job_ld.get("title") or "").strip()),
                "company_name": unescape(
                    (hiring.get("name") if isinstance(hiring, dict) else "")
                    or ""
                ),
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
        # No JobPosting block: fall back to the page itself.
        heading = soup.find("h1")
        title = heading.get_text(" ", strip=True) if heading else ""
        if not title and soup.title and soup.title.string:
            match = _TITLE_RE.match(soup.title.string.strip())
            title = match.group("title").strip() if match else ""
        if not title:
            return None
        company_header = soup.select_one(".company_header")
        company = (
            company_header.get_text(" ", strip=True) if company_header else ""
        )
        description_block = soup.select_one(".job_description")
        description = (
            normalizer.plain_text(str(description_block))
            if description_block
            else normalizer.plain_text(html)
        )
        deadline = None
        for item in soup.select("li.application-deadline"):
            text = item.get_text(" ", strip=True)
            text = re.sub(r"(?i)^closes:\s*", "", text).strip()
            deadline = self._parse_deadline_text(text)
            if deadline is not None:
                break
        employment = ""
        for item in soup.select(".job-type"):
            text = item.get_text(" ", strip=True).lower()
            if text in _KNOWN_EMPLOYMENT_TYPES:
                employment = text
                break
        return {
            "title": unescape(title),
            "company_name": unescape(company),
            "description": description.strip(),
            "location": "Nepal",
            "posted_date": None,
            "deadline": deadline,
            "employment_type": employment,
            "original_job_url": url,
            "source_job_id": slug,
        }

    @staticmethod
    def _parse_deadline_text(text: str) -> date | None:
        """Deadline from the page's "Closes: ..." line.

        The site writes month-first dates ("December 16, 2026"),
        which the shared ``normalizer.parse_date`` does not cover —
        so the month-first formats are tried here first, then the
        shared parser.
        """
        for fmt in ("%B %d, %Y", "%b %d, %Y"):
            try:
                from datetime import datetime

                return datetime.strptime(text.strip(), fmt).date()
            except ValueError:
                continue
        return normalizer.parse_date(text)

    @staticmethod
    def _job_posting_ld(soup: BeautifulSoup) -> dict | None:
        """The JobPosting block from the page's JSON-LD scripts.

        The block may sit directly in a script or inside an
        ``@graph`` array (the breadcrumb block on the same page uses
        @graph), so both shapes are searched.
        """
        for script in soup.find_all("script", type="application/ld+json"):
            if not script.string:
                continue
            try:
                data = json.loads(script.string)
            except (json.JSONDecodeError, TypeError):
                continue
            blocks = data if isinstance(data, list) else [data]
            for block in blocks:
                if not isinstance(block, dict):
                    continue
                if block.get("@type") == "JobPosting":
                    return block
                graph = block.get("@graph")
                if isinstance(graph, list):
                    for item in graph:
                        if (
                            isinstance(item, dict)
                            and item.get("@type") == "JobPosting"
                        ):
                            return item
        return None

    def _is_wanted(self, detail: dict) -> bool:
        """IT role (title + description) whose deadline has not passed."""
        deadline = detail.get("deadline")
        if isinstance(deadline, date) and deadline < timezone.localdate():
            return False
        # Multi-role bundle + near-empty description: the job
        # cannot be verified as IT from its own wording — a bundle
        # title alone ("Program Manager" among nurses) must not
        # admit it. Single-role titles are not caught by this rule.
        if (detail.get("title") or "").count(",") >= 2 and len(
            (detail.get("description") or "").strip()
        ) < 50:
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
            # The description states no salary figure ("Salary: As per
            # company policy"), so no salary is ever recorded.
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
