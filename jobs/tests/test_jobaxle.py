"""Tests for the JobAxle scraper.

Fixtures are trimmed from live fetches (2026-12-07): the sitemap
sample keeps 5 entries (one job slug twice, one non-job page), the
detail sample keeps only the <title> and the JobPosting JSON-LD
block of the Senior QA Engineer page, with its dates moved forward
so the listing is live in tests. Network is always mocked — no live
site is hit by any test here.
"""

import json
from datetime import date
from pathlib import Path
from unittest.mock import Mock

from django.test import TestCase

from jobs.models import Job, ScraperLog, Source
from scrapers import source_registry
from scrapers.sources.jobaxle import JobAxleScraper

FIXTURES = Path(__file__).resolve().parent / "fixtures"


def _load_text(name):
    return (FIXTURES / name).read_text(encoding="utf-8")


def _source(name="JobAxle", permission="Authorized", enabled=True, **overrides):
    data = {
        "source_name": name,
        "base_url": "https://jobaxle.com/",
        "source_type": "public_page",
        "collection_method": "test",
        "permission_status": permission,
        "is_enabled": enabled,
    }
    data.update(overrides)
    return Source.objects.create(**data)


def _jobaxle_ld(
    title,
    company,
    deadline="2027-01-15",
    posted="2026-12-01",
    description=None,
    employment="Full Time",
    location="Kathmandu",
):
    """Minimal detail page with a JobPosting JSON-LD block."""
    if description is None:
        description = f"{title} role. Python and Django work."
    ld = {
        "@context": "https://schema.org",
        "@type": "JobPosting",
        "title": title,
        "description": description,
        "datePosted": posted,
        "validThrough": deadline,
        "employmentType": employment,
        "hiringOrganization": {"@type": "Organization", "name": company},
        "jobLocation": {
            "@type": "Place",
            "address": {
                "@type": "PostalAddress",
                "addressLocality": location,
                "addressCountry": "NP",
            },
        },
        "baseSalary": {
            "@type": "MonetaryAmount",
            "currency": "NPR",
            "value": {
                "@type": "QuantitativeValue",
                "value": "negotiable",
                "unitText": "p.a.",
            },
        },
    }
    return (
        "<html><head>"
        f"<title>{title} Job In Nepal - {company} | Jobaxle.com</title>"
        '<script type="application/ld+json">'
        + json.dumps(ld)
        + "</script></head><body></body></html>"
    )


class JobAxleTests(TestCase):
    def _scraper(self):
        return JobAxleScraper(_source())

    def test_detail_entries_sorted_newest_first_and_non_jobs_dropped(self):
        scraper = self._scraper()
        entries = scraper._detail_entries(_load_text("jobaxle_sitemap_sample.xml"))
        # 4 job entries (one slug twice) — /about is not a job page.
        self.assertEqual(len(entries), 4)
        self.assertTrue(all("/jobs/" in url for url, _ in entries))
        self.assertEqual(
            [url.rsplit("/", 1)[-1] for url, _ in entries],
            [
                "senior-qa-engineer-35",
                "talent-acquisition-corporate-relations-officer-3",
                "junior-devops-engineer-4",
                "junior-devops-engineer-4",
            ],
        )

    def test_fetch_detail(self):
        scraper = self._scraper()
        scraper._get_text = lambda url, params=None, accept="text/html": _load_text(
            "jobaxle_detail_sample.html"
        )
        detail = scraper._fetch_detail(
            "https://jobaxle.com/jobs/senior-qa-engineer-35",
            "senior-qa-engineer-35",
        )
        self.assertIsNotNone(detail)
        self.assertEqual(detail["title"], "Senior QA Engineer")
        self.assertEqual(detail["company_name"], "Codewing Solutions")
        self.assertEqual(detail["location"], "Kathmandu")
        self.assertEqual(detail["posted_date"], date(2026, 12, 1))
        self.assertEqual(detail["deadline"], date(2027, 1, 15))
        self.assertEqual(detail["employment_type"], "full time")
        self.assertIn("Quality Strategy", detail["description"])

    def test_fetch_detail_falls_back_to_title_tag_without_json_ld(self):
        """No JobPosting block: parse title/company from <title>."""
        scraper = self._scraper()
        scraper._get_text = lambda url, params=None, accept="text/html": (
            "<html><head><title>SEO Specialist Job In Nepal - Acme Pvt. Ltd. | "
            "Jobaxle.com</title></head><body><h1>SEO Specialist</h1></body></html>"
        )
        detail = scraper._fetch_detail(
            "https://jobaxle.com/jobs/seo-specialist-1", "seo-specialist-1"
        )
        self.assertIsNotNone(detail)
        self.assertEqual(detail["title"], "SEO Specialist")
        self.assertEqual(detail["company_name"], "Acme Pvt. Ltd.")
        self.assertEqual(detail["location"], "Nepal")
        self.assertIsNone(detail["posted_date"])

    def test_expired_listings_are_skipped(self):
        scraper = self._scraper()
        self.assertFalse(
            scraper._is_wanted(
                {
                    "title": "Senior QA Engineer",
                    "description": "Quality assurance and software testing.",
                    "deadline": date(2026, 11, 27),
                }
            )
        )
        self.assertTrue(
            scraper._is_wanted(
                {
                    "title": "Senior QA Engineer",
                    "description": "Quality assurance and software testing.",
                    "deadline": date(2027, 1, 15),
                }
            )
        )
        # A non-IT role is skipped even with a live deadline.
        self.assertFalse(
            scraper._is_wanted(
                {
                    "title": "Talent Acquisition & Corporate Relations Officer",
                    "description": "Recruitment and employer relations work.",
                    "deadline": date(2027, 1, 15),
                }
            )
        )

    def test_parse_job_and_normalization(self):
        scraper = self._scraper()
        raw = {
            "title": "Senior QA Engineer",
            "company_name": "Codewing Solutions",
            "description": "Quality Strategy & Leadership. Define and drive software testing.",
            "location": "Kathmandu",
            "posted_date": date(2026, 12, 1),
            "deadline": date(2027, 1, 15),
            "employment_type": "full time",
            "original_job_url": "https://jobaxle.com/jobs/senior-qa-engineer-35",
            "source_job_id": "senior-qa-engineer-35",
        }
        data = scraper.normalize_job(scraper.parse_job(raw))
        self.assertEqual(data["title"], "Senior QA Engineer")
        self.assertEqual(data["company_name"], "Codewing Solutions")
        # baseSalary is "negotiable" — no salary is ever recorded.
        self.assertIsNone(data["salary_min"])
        self.assertIsNone(data["salary_max"])
        self.assertEqual(data["salary_currency"], "")
        self.assertEqual(data["job_category"], "QA & Testing")
        self.assertEqual(data["experience_level"], "Senior")
        self.assertEqual(data["job_type"], "full-time")
        self.assertEqual(data["location"], "Kathmandu")
        self.assertEqual(
            data["application_url"],
            "https://jobaxle.com/jobs/senior-qa-engineer-35",
        )

    def _collect_scraper(self, source=None):
        if source is None:
            source = _source()
        scraper = JobAxleScraper(source)
        requested: list[str] = []

        def _get_text(url, params=None, accept="text/html"):
            requested.append(url)
            if url == "https://jobaxle.com/sitemap.xml":
                return _load_text("jobaxle_sitemap_sample.xml")
            if "senior-qa-engineer-35" in url:
                return _load_text("jobaxle_detail_sample.html")
            if "junior-devops-engineer-4" in url:
                return _jobaxle_ld("Junior DevOps Engineer", "Aayulogic")
            if "talent-acquisition-corporate-relations-officer-3" in url:
                return _jobaxle_ld(
                    "Talent Acquisition & Corporate Relations Officer",
                    "JobAxle",
                    description="Recruitment and employer relations work.",
                )
            return "<html><body><p>Some other page.</p></body></html>"

        scraper._get_text = _get_text
        return scraper, requested

    def test_collect_adds_it_jobs_and_second_run_adds_nothing(self):
        scraper, requested = self._collect_scraper()
        result = scraper.collect()
        self.assertEqual(result["status"], "success")
        # 3 sitemap job slugs: the talent-acquisition role is not IT,
        # the other two are.
        self.assertEqual(result["jobs_added"], 2)
        self.assertEqual(Job.objects.filter(source_name="JobAxle").count(), 2)
        self.assertEqual(
            set(
                Job.objects.filter(source_name="JobAxle").values_list(
                    "title", flat=True
                )
            ),
            {"Senior QA Engineer", "Junior DevOps Engineer"},
        )
        self.assertEqual(
            Job.objects.get(title="Senior QA Engineer").company_name,
            "Codewing Solutions",
        )
        # The duplicated devops slug was fetched only once.
        self.assertEqual(
            requested.count("https://jobaxle.com/jobs/junior-devops-engineer-4"),
            1,
        )
        # Second run: both collected slugs are already known, so their
        # detail pages are not fetched again. The rejected
        # talent-acquisition slug is not in the database, so it is
        # re-checked and rejected again — nothing added, nothing found.
        fetched_before = len(requested)
        result = scraper.collect()
        new_requests = requested[fetched_before:]
        self.assertEqual(result["jobs_added"], 0)
        self.assertEqual(result["jobs_found"], 0)
        self.assertNotIn(
            "https://jobaxle.com/jobs/senior-qa-engineer-35", new_requests
        )
        self.assertNotIn(
            "https://jobaxle.com/jobs/junior-devops-engineer-4", new_requests
        )
        self.assertEqual(Job.objects.filter(source_name="JobAxle").count(), 2)

    def test_collect_skips_known_slugs_without_fetching(self):
        source = _source()
        Job.objects.create(
            title="Senior QA Engineer",
            company_name="Codewing Solutions",
            normalized_title="senior qa engineer",
            job_category="Other IT Roles",
            source_name="JobAxle",
            source_job_id="senior-qa-engineer-35",
            original_job_url="https://jobaxle.com/jobs/senior-qa-engineer-35",
        )
        scraper, requested = self._collect_scraper(source)
        result = scraper.collect()
        self.assertEqual(result["status"], "success")
        self.assertEqual(result["jobs_added"], 1)
        self.assertNotIn(
            "https://jobaxle.com/jobs/senior-qa-engineer-35", requested
        )
        self.assertEqual(Job.objects.filter(source_name="JobAxle").count(), 2)

    def test_invalid_listing_is_skipped_not_fatal(self):
        source = _source()
        scraper = JobAxleScraper(source)

        def _get_text(url, params=None, accept="text/html"):
            if url == "https://jobaxle.com/sitemap.xml":
                return _load_text("jobaxle_sitemap_sample.xml")
            if "senior-qa-engineer-35" in url:
                # No company: invalid, must be skipped, not fatal.
                # (A missing title is filtered out earlier as
                # non-IT, so it never reaches validation.)
                return _jobaxle_ld("Senior QA Engineer", "")
            if "junior-devops-engineer-4" in url:
                return _jobaxle_ld("Junior DevOps Engineer", "Aayulogic")
            return _jobaxle_ld(
                "Talent Acquisition & Corporate Relations Officer",
                "JobAxle",
                description="Recruitment and employer relations work.",
            )

        scraper._get_text = _get_text
        result = scraper.collect()
        self.assertEqual(result["status"], "partial")
        self.assertEqual(result["jobs_added"], 1)
        self.assertEqual(result["errors"], 1)
        self.assertEqual(Job.objects.filter(source_name="JobAxle").count(), 1)

    def test_403_blocks_and_disables_source(self):
        source = _source()
        scraper = JobAxleScraper(source)
        scraper.request_delay = 0
        response = Mock()
        response.status_code = 403
        response.headers = {}
        scraper.session = Mock()
        scraper.session.get.return_value = response
        result = scraper.collect()
        self.assertEqual(result["status"], "blocked")
        source.refresh_from_db()
        self.assertFalse(source.is_enabled)
        self.assertIn("403", source.last_error)
        log = ScraperLog.objects.get(source=source)
        self.assertEqual(log.status, "blocked")

    def test_registry_returns_jobaxle_for_authorized_source(self):
        source = _source()
        scraper = source_registry.get_scraper(source)
        self.assertIsInstance(scraper, JobAxleScraper)
        self.assertEqual(scraper.permission_status, "Authorized")
        self.assertIn("JobAxle", source_registry.registered_sources())
