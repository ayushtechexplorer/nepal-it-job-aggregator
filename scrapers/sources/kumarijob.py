"""Kumari Job scraper — sitemap + detail pages (no key, no login).

Permission granted by email from the Kumari Job team, 2026-12-06:
"We the kumarijob team give you full permission for your project"
— recorded in docs/source-permissions.md (sender address to be
confirmed). That email overrides the old "Prohibited" verdict (the
terms ban scraping); the email permission is the arrangement now.
robots.txt allows /sitemap.xml and /search and lists the sitemap index.

Collection policy: sitemap index (1 request) -> sitemap-jobs.xml
(1 request, ~244 URLs, newest first) -> detail pages for URLs not
already in the database (2s between requests, at most 20 per run).
The slug is the job title, so non-IT slugs are skipped without a
request: otherwise the 20-page budget is eaten by the newest chefs
and baristas and the IT jobs buried below them are never reached.
Detail pages are server-rendered; job data lives in a schema.org
JobPosting JSON-LD block — but the block is malformed on this site
(unescaped quotes inside the description HTML, and an unterminated
identifier value), so json.loads fails and the fields are extracted
with regexes instead. Salary comes from the Job Overview table
("Nrs. 30K-40K Monthly"). IT filtering uses title + description;
listings whose deadline already passed are skipped.
"""

from __future__ import annotations

import html
import json
import re
import xml.etree.ElementTree as ET
from datetime import date
from urllib.parse import urlparse

import requests
from bs4 import BeautifulSoup
from django.utils import timezone

from jobs.models import Job
from scrapers import normalizer
from scrapers.base_scraper import BaseScraper
from scrapers.source_registry import register

BASE_URL = "https://www.kumarijob.com/"
SITEMAP_INDEX_URL = "https://www.kumarijob.com/sitemap.xml"

# "<Role> Jobs In Nepal | <Company>" (the <title> of a detail page).
_TITLE_RE = re.compile(
    r"^(?P<title>.+?)\s+Jobs?\s+In\s+Nepal\s*\|\s*(?P<company>.+?)\s*$",
    re.IGNORECASE,
)
# The numeric job id at the start of the last URL segment:
# "78155-it-officer-1" -> "78155".
_JOB_ID_RE = re.compile(r"^(\d+)-")
# "Nrs. 30K-40K Monthly" / "Nrs. 50K" / "$1,200 - $1,500".
_SALARY_RE = re.compile(
    r"[$€£]?\s*([\d,]+(?:\.\d+)?)\s*([KM])?\s*"
    r"(?:[-–]\s*[$€£]?\s*([\d,]+(?:\.\d+)?)\s*([KM])?)?",
    re.IGNORECASE,
)
# A bare "&" in XML text (not part of an entity) breaks ElementTree.
_BARE_AMP_RE = re.compile(r"&(?!amp;|lt;|gt;|quot;|apos;|#\d+;|#x[0-9a-fA-F]+;)")


def _local_name(tag: str) -> str:
    """Element tag without its XML namespace."""
    return tag.rsplit("}", 1)[-1] if "}" in tag else tag


def _parse_salary_text(text: str) -> tuple:
    """Free-text salary ('Nrs. 30K-40K Monthly') -> (min, max, currency).

    Returns (None, None, "") when the text states no usable range.
    'K' means thousands, 'M' millions; a bare number is taken as
    stated. A single figure counts as both min and max.
    """
    if not text:
        return None, None, ""
    match = _SALARY_RE.search(text)
    if not match:
        return None, None, ""
    try:
        low = float(match.group(1).replace(",", ""))
        high = (
            float(match.group(3).replace(",", ""))
            if match.group(3)
            else low
        )
    except ValueError:
        return None, None, ""
    if (match.group(2) or "").upper() == "K":
        low *= 1000
    elif (match.group(2) or "").upper() == "M":
        low *= 1_000_000
    if match.group(3):
        if (match.group(4) or "").upper() == "K":
            high *= 1000
        elif (match.group(4) or "").upper() == "M":
            high *= 1_000_000
    elif (match.group(2) or "").upper() == "K":
        high *= 1000
    elif (match.group(2) or "").upper() == "M":
        high *= 1_000_000
    lowered = text.lower()
    # An explicit currency code wins: "Nrs. (AED 1,800–2,500)" is
    # dirhams, not rupees.
    if "aed" in lowered:
        currency = "AED"
    elif "inr" in lowered:
        currency = "INR"
    elif "nrs" in lowered or "rs." in lowered or "rs " in lowered:
        currency = "NPR"
    elif "$" in text:
        currency = "USD"
    else:
        currency = ""
    return low, high, currency


@register("Kumari Job")
class KumariJobScraper(BaseScraper):
    source_name = "Kumari Job"
    source_type = "public_page"
    base_url = BASE_URL
    collection_method = "Kumari Job sitemap + detail pages (JobPosting JSON-LD)"
    permission_status = "Authorized"
    attribution = "Job data provided by Kumari Job"
    attribution_url = "https://www.kumarijob.com"

    # HTML pages: slower than APIs, out of politeness.
    request_delay = 2.0
    # Same 60s as JobsNepal / Merojob — the other Nepali portals are slow.
    read_timeout = 60
    # At most this many detail pages per run (each is one request).
    max_detail_pages = 20

    def __init__(self, source, dry_run: bool = False, max_jobs: int = 100):
        super().__init__(source, dry_run=dry_run)
        self.max_jobs = max_jobs

    def _request(self, url, params=None, accept="application/json"):
        """One GET on a fresh connection.

        Kumari Job's server drops reused keep-alive connections: the
        first request on a session answers, the second hangs until the
        60s read timeout (verified live 2026-12-06). A fresh session
        per request answers in ~1s. This is not evasion — same honest
        User-Agent, same gentle pace; it only avoids a dead pooled
        connection.
        """
        self.session.close()
        self.session = requests.Session()
        return super()._request(url, params, accept)

    def fetch_jobs(self) -> list:
        """Sitemap index -> job sitemap -> new detail pages."""
        # The sitemap may not list every job, so the run is NOT
        # complete — the disappeared-listing sweep must not run.
        self._fetch_complete = False
        index_xml = self._get_text(SITEMAP_INDEX_URL, accept="application/xml")
        job_sitemap_url = self._jobs_sitemap_url(index_xml)
        if not job_sitemap_url:
            return []
        sitemap_xml = self._get_text(job_sitemap_url, accept="application/xml")
        entries = self._detail_entries(sitemap_xml)
        known = set(
            Job.objects.filter(source_name=self.source_name).values_list(
                "source_job_id", flat=True
            )
        )
        kept: list[dict] = []
        fetched = 0
        for url, _lastmod in entries:
            if len(kept) >= self.max_jobs or fetched >= self.max_detail_pages:
                break
            job_id = self._job_id(url)
            if not job_id or job_id in known:
                continue
            # The slug is the job title: skip non-IT slugs without
            # spending a request (or budget) on them.
            if not self._looks_it(url):
                continue
            fetched += 1
            detail = self._fetch_detail(url, job_id)
            if detail is not None and self._is_wanted(detail):
                kept.append(detail)
        return kept

    @staticmethod
    def _looks_it(url: str) -> bool:
        """True when the URL slug reads like an IT title.

        "78155-it-officer-1" -> "it officer". Title only — the full
        check (title + description) still runs on the fetched page,
        so a title that looks non-IT but describes IT work is never
        fetched; that recall trade-off is what keeps the 20-page
        budget from being eaten by non-IT listings.
        """
        slug = url.rstrip("/").rsplit("/", 1)[-1]
        title = re.sub(r"^\d+-", "", slug)
        title = re.sub(r"-\d+$", "", title)
        return normalizer.is_it_job(title.replace("-", " "), "")

    def _jobs_sitemap_url(self, index_xml: str) -> str | None:
        """The job sitemap URL from the sitemap index."""
        try:
            root = ET.fromstring(index_xml)
        except ET.ParseError:
            return None
        for element in root.iter():
            if _local_name(element.tag) == "loc" and element.text:
                url = element.text.strip()
                if "sitemap-jobs.xml" in url:
                    return url
        return None

    def _detail_entries(self, sitemap_xml: str) -> list[tuple[str, str]]:
        """(Detail URL, lastmod) pairs from the job sitemap, newest first.

        A bare "&" in the XML breaks ElementTree, so the text is
        sanitized and re-parsed on failure.
        """
        try:
            root = ET.fromstring(sitemap_xml)
        except ET.ParseError:
            try:
                root = ET.fromstring(_BARE_AMP_RE.sub("&amp;", sitemap_xml))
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
            if loc and urlparse(loc).netloc.endswith("kumarijob.com"):
                entries.append((loc, lastmod))
        # Newest first; entries without a lastmod go last.
        entries.sort(key=lambda item: item[1], reverse=True)
        return entries

    @staticmethod
    def _job_id(url: str) -> str | None:
        """The numeric job id from a detail URL, or None."""
        slug = url.rstrip("/").rsplit("/", 1)[-1]
        match = _JOB_ID_RE.match(slug)
        return match.group(1) if match else None

    def _fetch_detail(self, url: str, job_id: str) -> dict | None:
        """One detail page -> raw job dict, or None when unparseable.

        Primary source: the schema.org JobPosting JSON-LD block
        (title, description, hiringOrganization, jobLocation,
        datePosted, validThrough, employmentType). The block is
        malformed on this site, so the fields are read with regexes
        when json.loads fails. Salary and job level come from the
        Job Overview table. Fallback: the <title> tag ("<Role> Jobs
        In Nepal | <Company>") with the flattened page text as the
        description.
        """
        html = self._get_text(url)
        soup = BeautifulSoup(html, "html.parser")
        fields = self._job_posting_fields(soup)
        overview = self._overview(soup)
        if fields:
            salary_min, salary_max, currency = _parse_salary_text(
                overview.get("Salary", "")
            )
            return {
                "title": fields["title"],
                "company_name": fields["company_name"],
                "description": fields["description"],
                "location": fields["location"],
                "posted_date": fields["posted_date"],
                "deadline": fields["deadline"],
                "employment_type": fields["employment_type"],
                "seniority": overview.get("Job Level", ""),
                "salary_min": salary_min,
                "salary_max": salary_max,
                "salary_currency": currency,
                "original_job_url": url,
                "source_job_id": job_id,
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
            "seniority": overview.get("Job Level", ""),
            "salary_min": None,
            "salary_max": None,
            "salary_currency": "",
            "original_job_url": url,
            "source_job_id": job_id,
        }

    @staticmethod
    def _job_posting_fields(soup: BeautifulSoup) -> dict | None:
        """JobPosting fields from the page's JSON-LD scripts.

        json.loads first; the site's block is malformed (unescaped
        quotes inside the description HTML, unterminated identifier
        value), so regex extraction is the fallback that actually
        runs. Returns None when no usable title is found.
        """
        for script in soup.find_all("script", type="application/ld+json"):
            if not script.string:
                continue
            data = None
            for loader in (json.loads, lambda text: json.loads(text, strict=False)):
                try:
                    parsed = loader(script.string)
                except (json.JSONDecodeError, TypeError):
                    continue
                blocks = parsed if isinstance(parsed, list) else [parsed]
                for block in blocks:
                    if isinstance(block, dict) and block.get("@type") == "JobPosting":
                        data = block
                        break
                if data is not None:
                    break
            if data is not None:
                fields = KumariJobScraper._fields_from_block(data)
            else:
                fields = KumariJobScraper._fields_from_text(script.string)
            if fields is not None:
                # The site HTML-encodes "&" inside the JSON-LD strings
                # ("Technical Support &amp; Recieptionist") — unescape
                # so titles and companies are stored clean.
                for key in ("title", "company_name", "description", "location"):
                    fields[key] = html.unescape(fields[key] or "")
                return fields
        return None

    @staticmethod
    def _fields_from_block(block: dict) -> dict | None:
        """A parsed JobPosting block -> fields, or None without a title."""
        title = (block.get("title") or "").strip()
        if not title:
            return None
        hiring = block.get("hiringOrganization") or {}
        location = block.get("jobLocation") or {}
        address = location.get("address") or {}
        place = ""
        if isinstance(address, dict):
            place = (
                address.get("addressLocality")
                or address.get("streetAddress")
                or ""
            )
        elif address:
            place = str(address)
        employment = block.get("employmentType") or ""
        if isinstance(employment, list):
            employment = employment[0] if employment else ""
        return {
            "title": title,
            "company_name": (
                hiring.get("name") if isinstance(hiring, dict) else ""
            )
            or "",
            "description": normalizer.plain_text(block.get("description") or ""),
            "location": place.strip() or "Nepal",
            "posted_date": normalizer.parse_date(block.get("datePosted")),
            "deadline": normalizer.parse_date(block.get("validThrough")),
            "employment_type": str(employment).lower().replace("_", "-"),
        }

    @staticmethod
    def _fields_from_text(script_text: str) -> dict | None:
        """JobPosting fields pulled with regexes from malformed JSON-LD.

        The description runs up to the "identifier" key that follows
        it; every other field is a single-line "key": "value" pair.
        """
        title_match = re.search(r'"title":\s*"([^"]+)"', script_text)
        if not title_match:
            return None
        description_match = re.search(
            r'"description":\s*"(.*?)",\s*"identifier"',
            script_text,
            re.DOTALL,
        )
        org_match = re.search(
            r'"hiringOrganization":\s*\{[^}]*?"name":\s*"([^"]+)"',
            script_text,
            re.DOTALL,
        )
        locality_match = re.search(
            r'"addressLocality":\s*"([^"]+)"', script_text
        )
        posted_match = re.search(r'"datePosted":\s*"([^"]+)"', script_text)
        deadline_match = re.search(r'"validThrough":\s*"([^"]+)"', script_text)
        type_match = re.search(r'"employmentType":\s*"([^"]+)"', script_text)
        employment = type_match.group(1) if type_match else ""
        if isinstance(employment, list):
            employment = employment[0] if employment else ""
        return {
            "title": title_match.group(1).strip(),
            "company_name": org_match.group(1).strip() if org_match else "",
            "description": normalizer.plain_text(
                description_match.group(1) if description_match else ""
            ),
            "location": (
                locality_match.group(1).strip() if locality_match else ""
            )
            or "Nepal",
            "posted_date": normalizer.parse_date(
                posted_match.group(1) if posted_match else None
            ),
            "deadline": normalizer.parse_date(
                deadline_match.group(1) if deadline_match else None
            ),
            "employment_type": str(employment).lower().replace("_", "-"),
        }

    @staticmethod
    def _overview(soup: BeautifulSoup) -> dict[str, str]:
        """The Job Overview label -> value pairs (Salary, Job Level, ...)."""
        overview: dict[str, str] = {}
        for label in soup.find_all("span", class_="overview-label"):
            value = label.find_next_sibling("span", class_="overview-value")
            if value:
                overview[label.get_text(" ", strip=True)] = value.get_text(
                    " ", strip=True
                )
        return overview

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
            "seniority": raw.get("seniority") or "",
            "salary_min": raw.get("salary_min"),
            "salary_max": raw.get("salary_max"),
            "salary_currency": raw.get("salary_currency") or "",
            "posted_date": raw.get("posted_date"),
            "deadline": raw.get("deadline"),
            "application_url": raw.get("original_job_url") or None,
            "original_job_url": raw.get("original_job_url") or None,
            "source_job_id": raw.get("source_job_id"),
            "location": raw.get("location") or "Nepal",
        }
