"""Tests for the Mero Rojgari scraper.

Fixtures are trimmed from live fetches (2026-12-07): the sitemap
index keeps the two job_listing sitemaps and one non-job sitemap,
the job sitemap keeps 6 entries (one IT slug twice), and the detail
sample keeps only the parts the scraper reads from the real IT
Officer page, with its dates moved forward so the listing is live
in tests. Network is always mocked — no live site is hit by any
test here.
"""

import json
from datetime import date
from pathlib import Path
from unittest.mock import Mock

from django.test import TestCase

from jobs.models import Job, ScraperLog, Source
from scrapers import source_registry
from scrapers.sources.merorojgari import MeroRojgariScraper

FIXTURES = Path(__file__).resolve().parent / "fixtures"


def _load_text(name):
    return (FIXTURES / name).read_text(encoding="utf-8")


def _source(name="Mero Rojgari", permission="Authorized", enabled=True, **overrides):
    data = {
        "source_name": name,
        "base_url": "https://merorojgari.com/",
        "source_type": "public_page",
        "collection_method": "test",
        "permission_status": permission,
        "is_enabled": enabled,
    }
    data.update(overrides)
    return Source.objects.create(**data)


def _merorojgari_ld(
    title,
    company,
    deadline="2027-01-15",
    posted="2026-12-01",
    description=None,
    employment="FULL_TIME",
    location="Kathmandu",
):
    """Minimal detail page with a JobPosting JSON-LD block."""
    if description is None:
        description = f"<p>{title} role. Provide day-to-day IT support.</p>"
    ld = {
        "@context": "http://schema.org/",
        "@type": "JobPosting",
        "title": title,
        "description": description,
        "datePosted": posted,
        "validThrough": deadline,
        "employmentType": [employment],
        "hiringOrganization": {"@type": "Organization", "name": company},
        "jobLocation": {
            "@type": "Place",
            "address": {
                "@type": "PostalAddress",
                "addressCountry": "NP",
                "addressLocality": location,
            },
        },
        "directApply": True,
    }
    return (
        "<html><head>"
        f"<title>{title} | Latest Jobs in Nepal: Top Vacancies and Careers | Merorojgari</title>"
        '<script type="application/ld+json">'
        + json.dumps(ld)
        + "</script></head><body>"
        f"<h1>{title}</h1>"
        f'<div class="company_header">{company}</div>'
        "</body></html>"
    )


class MeroRojgariTests(TestCase):
    def _scraper(self):
        return MeroRojgariScraper(_source())

    def test_job_sitemap_urls_only_job_listings(self):
        scraper = self._scraper()
        urls = scraper._job_sitemap_urls(
            _load_text("merorojgari_sitemap_index_sample.xml")
        )
        self.assertEqual(
            urls,
            [
                "https://merorojgari.com/job_listing-sitemap1.xml",
                "https://merorojgari.com/job_listing-sitemap2.xml",
            ],
        )

    def test_detail_entries_sorted_newest_first(self):
        scraper = self._scraper()
        entries = scraper._detail_entries(
            _load_text("merorojgari_job_sitemap_sample.xml")
        )
        # 6 entries (one IT slug twice) — all are /job/ pages.
        self.assertEqual(len(entries), 6)
        self.assertTrue(all("/job/" in url for url, _ in entries))
        self.assertEqual(
            [url.rstrip("/").rsplit("/", 1)[-1] for url, _ in entries],
            [
                "sos-childrens-villages-nepal-full-time-procurement-officer",
                "math-teacher-science-teacher-english-teacher",
                "east-west-concern-pvt-ltd-bharatpur-full-time-delivery-boy",
                "golchha-group-nawalparasi-full-time-it-officer",
                "golchha-group-nawalparasi-full-time-it-officer",
                "workday-financial-system-administrator-remote",
            ],
        )

    def test_looks_it(self):
        scraper = self._scraper()
        # The bare "it" token catches roles the phrase check misses.
        self.assertTrue(
            scraper._looks_it(
                "https://merorojgari.com/job/golchha-group-nawalparasi-full-time-it-officer/"
            )
        )
        self.assertTrue(
            scraper._looks_it(
                "https://merorojgari.com/job/sanjeevani-college-of-medical-sciences-nepalgunj-full-time-medical-officer-staff-nurse-it-technician-rheumatologist/"
            )
        )
        self.assertTrue(
            scraper._looks_it(
                "https://merorojgari.com/job/workday-financial-system-administrator-remote/"
            )
        )
        self.assertTrue(
            scraper._looks_it(
                "https://merorojgari.com/job/east-west-concern-pvt-ltd-kathmandu-bharatpur-biratnagar-full-time-application-specialist/"
            )
        )
        # Non-IT slugs are skipped without a request.
        self.assertFalse(
            scraper._looks_it(
                "https://merorojgari.com/job/sos-childrens-villages-nepal-full-time-procurement-officer/"
            )
        )
        self.assertFalse(
            scraper._looks_it(
                "https://merorojgari.com/job/math-teacher-science-teacher-english-teacher/"
            )
        )
        self.assertFalse(
            scraper._looks_it(
                "https://merorojgari.com/job/east-west-concern-pvt-ltd-bharatpur-full-time-delivery-boy/"
            )
        )

    def test_fetch_detail_json_ld(self):
        scraper = self._scraper()
        scraper._get_text = lambda url, params=None, accept="text/html": _load_text(
            "merorojgari_detail_sample.html"
        )
        detail = scraper._fetch_detail(
            "https://merorojgari.com/job/golchha-group-nawalparasi-full-time-it-officer/",
            "golchha-group-nawalparasi-full-time-it-officer",
        )
        self.assertIsNotNone(detail)
        self.assertEqual(detail["title"], "IT Officer")
        self.assertEqual(detail["company_name"], "Golchha Group")
        self.assertEqual(detail["location"], "Nawalparasi")
        self.assertEqual(detail["posted_date"], date(2026, 12, 1))
        self.assertEqual(detail["deadline"], date(2027, 1, 15))
        self.assertEqual(detail["employment_type"], "full-time")
        self.assertIn("IT support", detail["description"])
        self.assertIn("LAN/WAN", detail["description"])

    def test_fetch_detail_multi_location_list(self):
        """jobLocation may be a list of Places — take the first."""
        ld = {
            "@context": "http://schema.org/",
            "@type": "JobPosting",
            "title": "Application Specialist",
            "description": "<p>Application support work.</p>",
            "datePosted": "2026-12-07",
            "validThrough": "2027-01-15",
            "employmentType": ["FULL_TIME"],
            "hiringOrganization": {"name": "East West Concern Pvt. Ltd."},
            "jobLocation": [
                {"address": {"addressLocality": "Kathmandu"}},
                {"address": {"addressLocality": "Bharatpur"}},
                {"address": {"addressLocality": "Biratnagar"}},
            ],
        }
        html = (
            "<html><head><script type=\"application/ld+json\">"
            + json.dumps(ld)
            + "</script></head><body><h1>Application Specialist</h1>"
            "</body></html>"
        )
        scraper = self._scraper()
        scraper._get_text = lambda url, params=None, accept="text/html": html
        detail = scraper._fetch_detail(
            "https://merorojgari.com/job/east-west-concern-pvt-ltd-kathmandu-bharatpur-biratnagar-full-time-application-specialist/",
            "east-west-concern-pvt-ltd-kathmandu-bharatpur-biratnagar-full-time-application-specialist",
        )
        self.assertIsNotNone(detail)
        self.assertEqual(detail["title"], "Application Specialist")
        self.assertEqual(detail["location"], "Kathmandu")

    def test_fetch_detail_unescapes_html_entities_in_title(self):
        """The site writes "&" as &#038; in its JSON-LD strings."""
        html = _merorojgari_ld(
            "Digital Marketing &#038; Growth Executive", "NConnect AI"
        )
        scraper = self._scraper()
        scraper._get_text = lambda url, params=None, accept="text/html": html
        detail = scraper._fetch_detail(
            "https://merorojgari.com/job/nconnect-ai-kathmandu-full-time-digital-marketing-growth-executive/",
            "nconnect-ai-kathmandu-full-time-digital-marketing-growth-executive",
        )
        self.assertIsNotNone(detail)
        self.assertEqual(detail["title"], "Digital Marketing & Growth Executive")

    def test_fetch_detail_finds_jobposting_inside_graph(self):
        """The JobPosting block may sit inside an @graph array."""
        ld = {
            "@context": "https://schema.org",
            "@graph": [
                {"@type": "BreadcrumbList", "itemListElement": []},
                {
                    "@type": "JobPosting",
                    "title": "IT Officer",
                    "description": "<p>IT support and networking work.</p>",
                    "datePosted": "2026-12-01",
                    "validThrough": "2027-01-15",
                    "employmentType": "FULL_TIME",
                    "hiringOrganization": {"name": "Golchha Group"},
                    "jobLocation": {
                        "address": {"addressLocality": "Nawalparasi"}
                    },
                },
            ],
        }
        html = (
            "<html><head><script type=\"application/ld+json\">"
            + json.dumps(ld)
            + "</script></head><body><h1>IT Officer</h1></body></html>"
        )
        scraper = self._scraper()
        scraper._get_text = lambda url, params=None, accept="text/html": html
        detail = scraper._fetch_detail(
            "https://merorojgari.com/job/golchha-group-nawalparasi-full-time-it-officer/",
            "golchha-group-nawalparasi-full-time-it-officer",
        )
        self.assertIsNotNone(detail)
        self.assertEqual(detail["title"], "IT Officer")
        self.assertEqual(detail["company_name"], "Golchha Group")
        self.assertEqual(detail["location"], "Nawalparasi")

    def test_fetch_detail_falls_back_to_page_without_json_ld(self):
        """No JobPosting block: h1, company header, description, deadline."""
        html = (
            "<html><head><title>IT Officer | Latest Jobs in Nepal: Top "
            "Vacancies and Careers | Merorojgari</title></head><body>"
            "<h1>IT Officer</h1>"
            '<div class="company_header">Golchha Group</div>'
            '<div class="job_description"><p>Provide day-to-day IT support '
            "and networking work.</p></div>"
            '<li class="application-deadline">Closes: January 15, 2027</li>'
            '<span class="job-type">Full Time</span>'
            "</body></html>"
        )
        scraper = self._scraper()
        scraper._get_text = lambda url, params=None, accept="text/html": html
        detail = scraper._fetch_detail(
            "https://merorojgari.com/job/golchha-group-nawalparasi-full-time-it-officer/",
            "golchha-group-nawalparasi-full-time-it-officer",
        )
        self.assertIsNotNone(detail)
        self.assertEqual(detail["title"], "IT Officer")
        self.assertEqual(detail["company_name"], "Golchha Group")
        self.assertEqual(detail["deadline"], date(2027, 1, 15))
        self.assertEqual(detail["employment_type"], "full time")
        self.assertIn("IT support", detail["description"])
        self.assertEqual(detail["location"], "Nepal")
        self.assertIsNone(detail["posted_date"])

    def test_expired_listings_are_skipped(self):
        scraper = self._scraper()
        self.assertFalse(
            scraper._is_wanted(
                {
                    "title": "IT Officer",
                    "description": "IT support and networking work.",
                    "deadline": date(2026, 11, 27),
                }
            )
        )
        self.assertTrue(
            scraper._is_wanted(
                {
                    "title": "IT Officer",
                    "description": "IT support and networking work.",
                    "deadline": date(2027, 1, 15),
                }
            )
        )
        # A non-IT role is skipped even with a live deadline.
        self.assertFalse(
            scraper._is_wanted(
                {
                    "title": "Procurement Officer",
                    "description": "Procurement and supply chain work.",
                    "deadline": date(2027, 1, 15),
                }
            )
        )
        # A multi-role bundle with a near-empty description is
        # skipped even though its title contains "Program Manager":
        # nothing in its own wording shows it is an IT job (live
        # case: District Hospital Bajura, description
        # "Tagged as: Bajura").
        self.assertFalse(
            scraper._is_wanted(
                {
                    "title": (
                        "Auxiliary Nurse Midwife (ANM), Anesthesia "
                        "Assistant, Program Manager, Staff Nurse, "
                        "Radiographer"
                    ),
                    "description": "Tagged as: Bajura",
                    "deadline": date(2027, 1, 15),
                }
            )
        )

    def test_parse_job_and_normalization(self):
        scraper = self._scraper()
        raw = {
            "title": "IT Officer",
            "company_name": "Golchha Group",
            "description": (
                "Position: IT Officer. Bachelor's degree in Information "
                "Technology. Freshers or candidates with 1-2 years of "
                "relevant experience. Strong knowledge of computer "
                "hardware, software, and networking. Good understanding "
                "of LAN/WAN. Provide day-to-day IT support to users and "
                "departments."
            ),
            "location": "Nawalparasi",
            "posted_date": date(2026, 12, 1),
            "deadline": date(2027, 1, 15),
            "employment_type": "full-time",
            "original_job_url": "https://merorojgari.com/job/golchha-group-nawalparasi-full-time-it-officer/",
            "source_job_id": "golchha-group-nawalparasi-full-time-it-officer",
        }
        data = scraper.normalize_job(scraper.parse_job(raw))
        self.assertEqual(data["title"], "IT Officer")
        self.assertEqual(data["company_name"], "Golchha Group")
        # The description states no salary figure ("As per company
        # policy"), so no salary is ever recorded.
        self.assertIsNone(data["salary_min"])
        self.assertIsNone(data["salary_max"])
        self.assertEqual(data["salary_currency"], "")
        self.assertEqual(data["job_category"], "Other IT Roles")
        self.assertEqual(data["experience_level"], "Fresher")
        self.assertEqual(data["job_type"], "full-time")
        self.assertEqual(data["location"], "Unknown")
        # The original text is preserved for the job details page.
        self.assertEqual(data["original_location"], "Nawalparasi")
        self.assertEqual(
            data["application_url"],
            "https://merorojgari.com/job/golchha-group-nawalparasi-full-time-it-officer/",
        )

    def _collect_scraper(self, source=None):
        if source is None:
            source = _source()
        scraper = MeroRojgariScraper(source)
        requested: list[str] = []

        def _get_text(url, params=None, accept="text/html"):
            requested.append(url)
            if url == "https://merorojgari.com/sitemap_index.xml":
                return _load_text("merorojgari_sitemap_index_sample.xml")
            if "job_listing-sitemap" in url:
                return _load_text("merorojgari_job_sitemap_sample.xml")
            if "golchha-group-nawalparasi-full-time-it-officer" in url:
                return _load_text("merorojgari_detail_sample.html")
            if "workday-financial-system-administrator-remote" in url:
                return _merorojgari_ld(
                    "Workday Financial System Administrator",
                    "Workday",
                    description="<p>Administer Workday financial systems, "
                    "user support and system configuration.</p>",
                )
            return "<html><body><p>Some other page.</p></body></html>"

        scraper._get_text = _get_text
        return scraper, requested

    def test_collect_adds_it_jobs_and_second_run_adds_nothing(self):
        scraper, requested = self._collect_scraper()
        result = scraper.collect()
        self.assertEqual(result["status"], "success")
        # 6 sitemap entries, but only the 2 IT-looking slugs are
        # fetched; both are IT, so both are added.
        self.assertEqual(result["jobs_added"], 2)
        self.assertEqual(Job.objects.filter(source_name="Mero Rojgari").count(), 2)
        self.assertEqual(
            set(
                Job.objects.filter(source_name="Mero Rojgari").values_list(
                    "title", flat=True
                )
            ),
            {"IT Officer", "Workday Financial System Administrator"},
        )
        self.assertEqual(
            Job.objects.get(title="IT Officer").company_name, "Golchha Group"
        )
        self.assertEqual(
            Job.objects.get(
                title="Workday Financial System Administrator"
            ).job_category,
            "Cybersecurity & Networking",
        )
        # Non-IT slugs were never fetched at all.
        self.assertNotIn(
            "https://merorojgari.com/job/sos-childrens-villages-nepal-full-time-procurement-officer/",
            requested,
        )
        self.assertNotIn(
            "https://merorojgari.com/job/math-teacher-science-teacher-english-teacher/",
            requested,
        )
        # The duplicated IT Officer slug was fetched only once.
        self.assertEqual(
            requested.count(
                "https://merorojgari.com/job/golchha-group-nawalparasi-full-time-it-officer/"
            ),
            1,
        )
        # Second run: both collected slugs are already known, so
        # their detail pages are not fetched again.
        fetched_before = len(requested)
        result = scraper.collect()
        new_requests = requested[fetched_before:]
        self.assertEqual(result["jobs_added"], 0)
        self.assertEqual(result["jobs_found"], 0)
        self.assertNotIn(
            "https://merorojgari.com/job/golchha-group-nawalparasi-full-time-it-officer/",
            new_requests,
        )
        self.assertNotIn(
            "https://merorojgari.com/job/workday-financial-system-administrator-remote/",
            new_requests,
        )
        self.assertEqual(Job.objects.filter(source_name="Mero Rojgari").count(), 2)

    def test_collect_skips_known_slugs_without_fetching(self):
        source = _source()
        Job.objects.create(
            title="IT Officer",
            company_name="Golchha Group",
            normalized_title="it officer",
            job_category="Other IT Roles",
            source_name="Mero Rojgari",
            source_job_id="golchha-group-nawalparasi-full-time-it-officer",
            original_job_url="https://merorojgari.com/job/golchha-group-nawalparasi-full-time-it-officer/",
        )
        scraper, requested = self._collect_scraper(source)
        result = scraper.collect()
        self.assertEqual(result["status"], "success")
        self.assertEqual(result["jobs_added"], 1)
        self.assertNotIn(
            "https://merorojgari.com/job/golchha-group-nawalparasi-full-time-it-officer/",
            requested,
        )
        self.assertEqual(Job.objects.filter(source_name="Mero Rojgari").count(), 2)

    def test_invalid_listing_is_skipped_not_fatal(self):
        source = _source()
        scraper = MeroRojgariScraper(source)

        def _get_text(url, params=None, accept="text/html"):
            if url == "https://merorojgari.com/sitemap_index.xml":
                return _load_text("merorojgari_sitemap_index_sample.xml")
            if "job_listing-sitemap" in url:
                return _load_text("merorojgari_job_sitemap_sample.xml")
            if "golchha-group-nawalparasi-full-time-it-officer" in url:
                # No company: invalid, must be skipped, not fatal.
                return _merorojgari_ld("IT Officer", "")
            if "workday-financial-system-administrator-remote" in url:
                return _merorojgari_ld(
                    "Workday Financial System Administrator",
                    "Workday",
                    description="<p>Administer Workday financial systems, "
                    "user support and system configuration.</p>",
                )
            return "<html><body><p>Some other page.</p></body></html>"

        scraper._get_text = _get_text
        result = scraper.collect()
        self.assertEqual(result["status"], "partial")
        self.assertEqual(result["jobs_added"], 1)
        self.assertEqual(result["errors"], 1)
        self.assertEqual(Job.objects.filter(source_name="Mero Rojgari").count(), 1)

    def test_403_blocks_and_disables_source(self):
        source = _source()
        scraper = MeroRojgariScraper(source)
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

    def test_registry_returns_merorojgari_for_authorized_source(self):
        source = _source()
        scraper = source_registry.get_scraper(source)
        self.assertIsInstance(scraper, MeroRojgariScraper)
        self.assertEqual(scraper.permission_status, "Authorized")
        self.assertIn("Mero Rojgari", source_registry.registered_sources())
