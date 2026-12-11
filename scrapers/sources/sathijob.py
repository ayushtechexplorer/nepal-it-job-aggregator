"""SathiJob scraper — flat sitemap + detail pages (no key, no login).

Verdict: Public access permitted. robots.txt (fetched 2026-12-07)
says ``User-agent: *`` / ``Allow: /`` and lists the sitemap
(``Sitemap: https://sathijob.com/sitemap.xml``); it disallows only
/docs, /dashboard/, /api/, /onboarding/, /checkout/, /verify/,
/login/recovery/, /403, /all-opportunities, /private-internship and
assessment start/result pages — none of them job listings. No
terms-of-service page exists in the sitemap and no scraping ban was
found anywhere. The user says he got permission from the SathiJob
team, but no screenshot was shown — recorded exactly that way in
docs/source-permissions.md, so this is NOT recorded as Authorized.
InternSathi (internsathi.com) is a sister site of the same company
but a SEPARATE source with its own verdict (Permission required) —
nothing is collected from it here.

Collection policy: flat sitemap (1 request, 608 URLs on
2026-12-07) -> detail pages for IT-looking URLs not already in the
database (2s between requests, at most 20 per run, in sitemap
order). Detail pages are Next.js, server-rendered; job data lives
in a schema.org JobPosting JSON-LD block: title, description,
hiringOrganization, jobLocation, datePosted, validThrough,
employmentType. No salary figure is stated in the block, so no
salary is ever recorded. IT filtering uses title + description;
listings whose deadline already passed are skipped.

Sitemap quirks, found live 2026-12-07:
- Every entry carries the SAME lastmod (the sitemap generation
  time), so lastmod cannot order anything. The sitemap itself lists
  newest first (detail slugs carry descending numeric ids), so
  entries are walked in sitemap order, not sorted.
- The sitemap mixes 69 category pages (/jobs/it,
  /jobs/information-technology, /jobs/backend-development, ...) with
  145 detail pages. Detail slugs always carry a level token
  (entrylevel/juniorlevel/midlevel/seniorlevel) and a type or
  arrangement token (fulltime/parttime/onsite/remote/hybrid);
  category slugs carry neither, so the level+type test keeps
  category pages out without fetching them.
- The /jobs/it category page itself lists no jobs in its raw HTML
  (jobs load client-side), so it is not a usable listing source.
- Titles in the JSON-LD carry a job-id suffix in several shapes —
  "(ID 1323)", "ID-1309", "ID 1247", "ID- 1280", or a bare number
  ("Digital Marketing Associate 1332") — all stripped on read, so
  stored titles are clean. A bare trailing 3–4 digit number is
  stripped only when it matches a number in the listing's slug, so
  a real trailing number in a title is never removed. The first
  live run (2026-12-07) stored the raw suffixed titles; they were
  deleted and re-collected after this cleanup was added.
  The description HTML uses
  ``&nbsp;`` and ``&#39;`` entities (handled by
  ``normalizer.plain_text``). ``jobLocationType`` is TELECOMMUTE on
  remote postings, but the normalizer derives work arrangement from
  location + description text only, so a remote posting is recorded
  as stated and its arrangement stays Not Specified unless its
  description says "remote".

Slug pre-filter (KumariJob/Mero Rojgari precedent): a detail page
is fetched only when its slug looks IT — ``normalizer.is_it_job``
on the slug text, or a standalone IT token in the slug ("it",
"software", "computer", "system", "application", "data", ...).
Without it, the 20-page budget would be eaten every run by the
newest non-IT postings (of 145 detail pages, only 18 look IT on
2026-12-07) and the IT jobs would never be reached. Recall
trade-off, as with KumariJob: an IT job whose slug carries no IT
word is never fetched. The full title+description check still runs
on every fetched page, so the pre-filter can only skip fetches,
never admit a non-IT job.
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

BASE_URL = "https://sathijob.com/"
SITEMAP_URL = "https://sathijob.com/sitemap.xml"

# "AI Engineer – Local SEO & Backlinking (ID 1323) at Talentsathi in
# Kathmandu | SathiJob"
_TITLE_RE = re.compile(
    r"^(?P<title>.+?)\s+at\s+(?P<company>.+?)\s+in\s+(?P<location>.+?)"
    r"\s*\|\s*SathiJob\s*$",
    re.IGNORECASE,
)
# Trailing "(ID 1323)" suffix the site puts on every listing title.
_ID_SUFFIX_RE = re.compile(r"\s*\(ID\s*\d+\)\s*$", re.IGNORECASE)
# Detail slugs always carry one of these level tokens; category
# slugs (/jobs/it, /jobs/seo, ...) carry none of them.
_LEVEL_TOKENS = frozenset(
    {"entrylevel", "juniorlevel", "midlevel", "seniorlevel"}
)
# ... and one of these type/arrangement tokens.
_TYPE_TOKENS = frozenset(
    {"fulltime", "parttime", "onsite", "remote", "hybrid", "internship", "contract"}
)
# Standalone slug tokens that mark a listing as worth fetching even
# when the phrase-based IT check on the slug text misses it.
# Deliberately NOT included: "engineer" (site/mining/industrial
# engineers), "analyst" (actuarial analysts), "support" (health
# support staff), "digital" (digital marketing) — too noisy.
# (Same set as Mero Rojgari.)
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


def _local_name(tag: str) -> str:
    """Element tag without its XML namespace."""
    return tag.rsplit("}", 1)[-1] if "}" in tag else tag


def _clean_title(title: str, slug: str = "") -> str:
    """Title with the site's job-id suffix removed.

    The suffix takes several live shapes: "(ID 1323)", "ID-1309",
    "ID 1247", "ID- 1280", or a bare number ("Digital Marketing
    Associate 1332"). A bare trailing 3–4 digit number is stripped
    only when it matches a number in the listing's slug, so a real
    trailing number in a title is never removed.
    """
    text = unescape((title or "").strip())
    text = _ID_SUFFIX_RE.sub("", text).strip()
    text = re.sub(r"\s*ID\s*[-:]?\s*\d+\s*$", "", text, flags=re.IGNORECASE).strip()
    bare = re.search(r"\s+(\d{3,4})\s*$", text)
    if bare and slug and bare.group(1) in slug.split("-"):
        text = text[: bare.start()].strip()
    return text


@register("SathiJob")
class SathiJobScraper(BaseScraper):
    source_name = "SathiJob"
    source_type = "public_page"
    base_url = BASE_URL
    collection_method = "SathiJob sitemap + detail pages (JobPosting JSON-LD)"
    permission_status = "Public access permitted"
    attribution = "Job data provided by SathiJob"
    attribution_url = "https://sathijob.com"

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
        """Flat sitemap -> new IT-looking detail pages, sitemap order."""
        # A run only walks the newest 20 IT-looking detail pages, so
        # the run is NOT complete — the disappeared-listing sweep
        # must not run.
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
        for url in entries:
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
    def _detail_entries(sitemap_xml: str) -> list[str]:
        """Detail-page URLs from the flat sitemap, in sitemap order.

        Only /jobs/ URLs on sathijob.com whose slug carries a level
        token and a type/arrangement token count — the sitemap also
        lists category pages (/jobs/it, /jobs/seo, ...), company
        pages and static pages, none of which are listings. The
        sitemap's own order is newest first (its lastmod is the same
        timestamp on every entry, so it cannot order anything), so
        entries are returned as listed, not sorted.
        """
        try:
            root = ET.fromstring(sitemap_xml)
        except ET.ParseError:
            return []
        entries: list[str] = []
        for url_element in root.iter():
            if _local_name(url_element.tag) != "url":
                continue
            loc = None
            for child in url_element:
                if _local_name(child.tag) == "loc" and child.text:
                    loc = child.text.strip()
            if not loc:
                continue
            parsed = urlparse(loc)
            if not parsed.netloc.endswith("sathijob.com"):
                continue
            if not parsed.path.startswith("/jobs/"):
                continue
            tokens = set(parsed.path.rstrip("/").rsplit("/", 1)[-1].split("-"))
            if not (tokens & _LEVEL_TOKENS):
                continue
            if not (tokens & _TYPE_TOKENS):
                continue
            entries.append(loc)
        return entries

    @staticmethod
    def _looks_it(url: str) -> bool:
        """True when the URL slug reads like an IT listing.

        Either the phrase-based IT check on the slug text or a
        standalone IT token in the slug passes it. The full check
        (title + description) still runs on the fetched page.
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
        <title> tag ("<Role> (ID N) at <Company> in <Location> |
        SathiJob") with the flattened page text as the description.
        """
        html = self._get_text(url)
        soup = BeautifulSoup(html, "html.parser")
        job_ld = self._job_posting_ld(soup)
        if job_ld:
            hiring = job_ld.get("hiringOrganization") or {}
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
                "title": _clean_title(job_ld.get("title") or "", slug),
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
            "title": _clean_title(title_match.group("title"), slug),
            "company_name": unescape(title_match.group("company").strip()),
            "description": description.strip(),
            "location": title_match.group("location").strip() or "Nepal",
            "posted_date": None,
            "deadline": None,
            "employment_type": "",
            "original_job_url": url,
            "source_job_id": slug,
        }

    @staticmethod
    def _job_posting_ld(soup: BeautifulSoup) -> dict | None:
        """The JobPosting block from the page's JSON-LD scripts.

        The block may sit directly in a script or inside an
        ``@graph`` array, so both shapes are searched.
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
        # admit it. (Lesson from the Mero Rojgari build, 2026-12-07:
        # a hospital bundle was collected on its title alone.)
        # Single-role titles are not caught by this rule.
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
            # No salary figure is stated in the JobPosting block, so
            # no salary is ever recorded.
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
