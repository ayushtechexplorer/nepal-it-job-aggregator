"""We Work Remotely scraper — official public RSS (no key required).

Verdict in docs/source-inventory.md: Authorized. The RSS page states
"Anyone can use the feed, all we ask is that you attribute the links
back to We Work Remotely."

Collection policy: two IT category feeds (Programming and DevOps &
Sysadmin) — the site-wide feed would pull in design, marketing and
other non-IT roles. One request per feed per run. A feed that fails
is skipped and the other still runs; the run only fails when every
feed fails.

Titles arrive as "Company: Role". The ``region`` field carries the
eligibility signal: "Anywhere in the World" is open to Nepal;
"Latin America Only" / "USA Only" / "Europe Only" are not. A listing
with no region is kept only when its description states no explicit
region restriction (see normalizer.has_region_restriction).
"""

from __future__ import annotations

from email.utils import parsedate_to_datetime

import feedparser

from scrapers import normalizer
from scrapers.base_scraper import BaseScraper, ScraperError
from scrapers.source_registry import register

FEED_URLS = (
    "https://weworkremotely.com/categories/remote-programming-jobs.rss",
    "https://weworkremotely.com/categories/remote-devops-sysadmin-jobs.rss",
)


def _parse_rss_date(value):
    """RFC 2822 / ISO date string -> date, or None."""
    if not value:
        return None
    try:
        return parsedate_to_datetime(str(value)).date()
    except (TypeError, ValueError, OverflowError):
        return normalizer.parse_date(value)


@register("We Work Remotely")
class WeWorkRemotelyScraper(BaseScraper):
    source_name = "We Work Remotely"
    source_type = "rss_feed"
    base_url = "https://weworkremotely.com/"
    collection_method = "We Work Remotely RSS (programming + DevOps feeds)"
    permission_status = "Authorized"
    attribution = "Job data provided by We Work Remotely"
    attribution_url = "https://weworkremotely.com"

    def __init__(self, source, dry_run: bool = False, max_jobs: int = 100):
        super().__init__(source, dry_run=dry_run)
        self.max_jobs = max_jobs

    def fetch_jobs(self) -> list:
        """Fetch the category feeds; keep IT jobs open to Nepal."""
        # Only two of the site's categories are walked, so the run is
        # NOT complete — the disappeared-listing sweep must not run.
        self._fetch_complete = False
        kept: list[dict] = []
        seen_ids: set[str] = set()
        feed_errors: list[str] = []
        for feed_url in FEED_URLS:
            try:
                text = self._get_text(
                    feed_url, accept="application/rss+xml, application/xml"
                )
            except Exception as exc:  # one bad feed must not kill the run
                feed_errors.append(f"{feed_url}: {exc}")
                continue
            parsed = feedparser.parse(text)
            for entry in parsed.entries or []:
                if len(kept) >= self.max_jobs:
                    return kept
                guid = entry.get("id") or entry.get("link") or ""
                if guid in seen_ids:
                    continue  # same job in both category feeds
                seen_ids.add(guid)
                if self._is_wanted(entry):
                    kept.append(entry)
        if not kept and feed_errors:
            raise ScraperError("; ".join(feed_errors))
        return kept

    @staticmethod
    def _entry_description(entry) -> str:
        """Description: feedparser stores <description> as 'summary'."""
        return normalizer.plain_text(
            entry.get("description") or entry.get("summary") or ""
        )

    @staticmethod
    def _entry_category(entry) -> str:
        """Category: feedparser maps <category> to tags[].term."""
        tags = entry.get("tags") or []
        if tags:
            return tags[0].get("term", "") or ""
        return entry.get("category") or ""

    def _is_wanted(self, entry) -> bool:
        """IT role AND open to Nepal (region field + description text)."""
        title = entry.get("title") or ""
        company, role = self._split_title(title)
        if not company or not role:
            return False
        description = self._entry_description(entry)
        region = (entry.get("region") or "").strip()
        if not self._region_is_eligible(region, description):
            return False
        category = self._entry_category(entry)
        skills = normalizer.extract_skills(f"{role} {description}")
        return normalizer.is_it_job(
            role, description, source_categories=[category] if category else [], skills=skills
        )

    @staticmethod
    def _split_title(title: str) -> tuple[str, str]:
        """'Company: Role' -> (company, role); ('', '') when malformed."""
        if ": " in title:
            company, role = title.split(": ", 1)
            return company.strip(), role.strip()
        return "", ""

    @staticmethod
    def _region_is_eligible(region: str, description: str) -> bool:
        """Region field + description restriction check."""
        if normalizer.has_region_restriction(description):
            return False
        lowered = (region or "").strip().lower()
        if not lowered:
            return True  # no restriction stated
        if lowered in ("remote", "anywhere", "worldwide", "anywhere in the world"):
            return True
        if "anywhere" in lowered or "world" in lowered or "nepal" in lowered:
            return True
        # A named place ("California", "Europe", "Latin America Only")
        # is a restriction to somewhere that is not Nepal.
        return False

    def parse_job(self, entry) -> dict:
        """One RSS entry -> dict of Job fields (unnormalized)."""
        title = entry.get("title") or ""
        company, role = self._split_title(title)
        description = self._entry_description(entry)
        region = (entry.get("region") or "").strip()
        return {
            "title": role,
            "company_name": company,
            "description": description,
            "requirements": description,
            "employment_type": "",
            "seniority": "",
            "salary_min": None,
            "salary_max": None,
            "salary_currency": "",
            "posted_date": _parse_rss_date(entry.get("published")),
            "deadline": _parse_rss_date(entry.get("expires_at")),
            "application_url": entry.get("link") or None,
            "original_job_url": entry.get("link") or None,
            "source_job_id": entry.get("id") or entry.get("link") or None,
            "location": region or "Remote — Worldwide",
        }
