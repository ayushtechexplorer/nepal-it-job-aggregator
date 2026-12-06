"""Tests for the Himalayas scraper — saved fixture only, no network.

The live verification run is done once by hand (see the Phase 3
report); automated tests never hit the real API.
"""

import json
from datetime import date
from pathlib import Path

from django.test import TestCase

from jobs.models import Job, Source
from scrapers.sources.himalayas import (
    HimalayasScraper,
    _is_nepal_eligible,
    _location_label,
    _plain_text,
)

FIXTURE_PATH = Path(__file__).resolve().parent / "fixtures" / "himalayas_sample.json"


def _fixture_jobs():
    with open(FIXTURE_PATH, encoding="utf-8") as handle:
        return json.load(handle)["jobs"]


def _source():
    source, _ = Source.objects.get_or_create(
        source_name="Himalayas",
        defaults={
            "base_url": "https://himalayas.app/",
            "source_type": "official_api",
            "collection_method": "Himalayas JSON API (browse endpoint, cursor pages)",
            "permission_status": "Authorized",
            "is_enabled": True,
            "collection_interval": 60,
        },
    )
    return source


class PlainTextTests(TestCase):
    def test_html_is_stripped(self):
        self.assertEqual(
            _plain_text("<p>Python and <strong>Django</strong> work.</p>"),
            "Python and Django work.",
        )
        self.assertEqual(_plain_text(""), "")


class NepalEligibilityTests(TestCase):
    def test_worldwide_is_eligible(self):
        self.assertTrue(_is_nepal_eligible([]))

    def test_nepal_listed_is_eligible(self):
        self.assertTrue(_is_nepal_eligible(["NP"]))
        self.assertTrue(_is_nepal_eligible(["US", "NP"]))

    def test_us_only_is_not_eligible(self):
        self.assertFalse(_is_nepal_eligible(["US"]))

    def test_location_labels(self):
        self.assertEqual(_location_label([]), "Remote — Worldwide")
        self.assertEqual(_location_label(["NP"]), "Remote — Nepal")
        self.assertEqual(_location_label(["US"]), "Remote — United States")


class ParseJobTests(TestCase):
    def test_python_job_parses(self):
        scraper = HimalayasScraper(_source())
        data = scraper.parse_job(_fixture_jobs()[0])
        self.assertEqual(data["title"], "Python / Django Developer")
        self.assertEqual(data["company_name"], "Acme Labs")
        self.assertEqual(data["source_job_id"], "fixture-job-1")
        self.assertEqual(data["salary_min"], 3000)
        self.assertEqual(data["salary_max"], 5000)
        self.assertEqual(data["salary_currency"], "USD")
        self.assertEqual(data["posted_date"], 1764806400)
        self.assertEqual(data["deadline"], 1798761600)
        self.assertEqual(
            data["application_url"],
            "https://himalayas.app/jobs/python-django-developer-acme",
        )
        self.assertEqual(data["location"], "Remote — Worldwide")
        self.assertNotIn("<", data["description"])  # HTML stripped

    def test_normalized_python_job(self):
        scraper = HimalayasScraper(_source())
        data = scraper.normalize_job(scraper.parse_job(_fixture_jobs()[0]))
        self.assertEqual(data["normalized_title"], "python / django developer")
        self.assertEqual(data["job_category"], "Python and Backend")
        self.assertEqual(data["experience_level"], "Mid-level")
        self.assertEqual(data["job_type"], "full-time")
        self.assertEqual(data["work_arrangement"], "Remote")
        self.assertEqual(data["posted_date"], date(2025, 12, 4))
        self.assertEqual(data["deadline"], date(2027, 1, 1))
        self.assertIn("Python", data["required_skills"])
        self.assertIn("Django", data["required_skills"])


class WantedFilterTests(TestCase):
    def test_fixture_wanted_flags(self):
        scraper = HimalayasScraper(_source())
        jobs = _fixture_jobs()
        self.assertTrue(scraper._is_wanted(jobs[0]))   # Python, worldwide
        self.assertFalse(scraper._is_wanted(jobs[1]))  # US-only
        self.assertFalse(scraper._is_wanted(jobs[2]))  # marketing, not IT
        self.assertTrue(scraper._is_wanted(jobs[3]))   # data analyst, worldwide


class FetchJobsTests(TestCase):
    """The search page-walk, with the network mocked."""

    def test_page_walk_collects_wanted_jobs_across_pages(self):
        source = _source()
        scraper = HimalayasScraper(source, max_jobs=10, max_pages=2)
        scraper.request_delay = 0
        jobs = _fixture_jobs()
        page1 = {"jobs": jobs[:2], "totalCount": 3}
        page2 = {"jobs": jobs[2:], "totalCount": 3}
        scraper._get = lambda url, params=None: (
            page1 if params.get("page") == 1 else page2
        )
        kept = scraper.fetch_jobs()
        # Page 1: Python job kept, US-only dropped. Page 2: marketing
        # dropped, data analyst kept.
        self.assertEqual([job["guid"] for job in kept],
                         ["fixture-job-1", "fixture-job-4"])

    def test_empty_page_stops_the_walk(self):
        source = _source()
        scraper = HimalayasScraper(source, max_jobs=10, max_pages=5)
        scraper.request_delay = 0
        calls = []

        def fake_get(url, params=None):
            calls.append(params.get("page"))
            return {"jobs": [], "totalCount": 0}

        scraper._get = fake_get
        self.assertEqual(scraper.fetch_jobs(), [])
        self.assertEqual(calls, [1])


class CollectWithFixtureTests(TestCase):
    def _collect_with_fixture(self, **kwargs):
        source = _source()
        scraper = HimalayasScraper(source, **kwargs)
        scraper.request_delay = 0
        with open(FIXTURE_PATH, encoding="utf-8") as handle:
            envelope = json.load(handle)
        scraper._get = lambda url, params=None: envelope
        return source, scraper.collect()

    def test_collect_adds_only_wanted_jobs(self):
        source, result = self._collect_with_fixture()
        self.assertEqual(result["status"], "success")
        self.assertEqual(result["jobs_found"], 2)
        self.assertEqual(result["jobs_added"], 2)
        self.assertEqual(result["duplicates_found"], 0)
        self.assertEqual(Job.objects.count(), 2)
        titles = sorted(Job.objects.values_list("title", flat=True))
        self.assertEqual(
            titles, ["Junior Data Analyst", "Python / Django Developer"]
        )

    def test_second_collect_is_all_duplicates(self):
        self._collect_with_fixture()
        source, result = self._collect_with_fixture()
        self.assertEqual(result["jobs_added"], 0)
        self.assertEqual(result["duplicates_found"], 2)
        self.assertEqual(Job.objects.count(), 2)

    def test_dry_run_writes_nothing(self):
        source, result = self._collect_with_fixture(dry_run=True)
        self.assertEqual(result["jobs_found"], 2)
        self.assertEqual(Job.objects.count(), 0)

    def test_attribution_is_declared(self):
        self.assertEqual(
            HimalayasScraper.attribution, "Job data provided by Himalayas"
        )
        self.assertEqual(HimalayasScraper.attribution_url, "https://himalayas.app")
