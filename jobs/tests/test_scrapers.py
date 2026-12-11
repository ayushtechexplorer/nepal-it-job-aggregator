"""Tests for the base scraper, registry, and collect() flow.

Network is always mocked — no live site is hit by any test here.
"""

from datetime import date
from unittest.mock import Mock

import requests
from django.test import TestCase

from jobs.models import Job, ScraperLog, Source
from scrapers import source_registry
from scrapers.base_scraper import (
    BaseScraper,
    BlockedError,
    InvalidJobError,
    SourceDisabled,
    SourceNotCollectable,
    SourceNotRegistered,
)
from scrapers.sources.himalayas import HimalayasScraper


def _source(name="Himalayas", permission="Authorized", enabled=True, **overrides):
    data = {
        "source_name": name,
        "base_url": "https://example.com/",
        "source_type": "official_api",
        "collection_method": "test",
        "permission_status": permission,
        "is_enabled": enabled,
    }
    data.update(overrides)
    return Source.objects.create(**data)


def _raw_job(**overrides):
    """A parse_job-shaped dict (what a source parser returns)."""
    data = {
        "title": "Python Developer",
        "company_name": "Acme Labs",
        "description": "Python and Django work.",
        "requirements": "2-4 years of Python.",
        "employment_type": "Full-time",
        "seniority": "",
        "salary_min": None,
        "salary_max": None,
        "salary_currency": "",
        "posted_date": date(2025, 12, 4),
        "deadline": None,
        "application_url": "https://example.com/jobs/1",
        "original_job_url": "https://example.com/jobs/1",
        "source_job_id": "test-1",
        "location": "Remote — Worldwide",
    }
    data.update(overrides)
    return data


class FakeScraper(BaseScraper):
    """A scraper whose fetch returns canned payloads (no network)."""

    source_name = "TestSource"
    permission_status = "Authorized"

    def __init__(self, source, payloads, dry_run=False):
        super().__init__(source, dry_run=dry_run)
        self._payloads = payloads
        self.request_delay = 0

    def fetch_jobs(self):
        return list(self._payloads)

    def parse_job(self, raw):
        return dict(raw)


class RegistryTests(TestCase):
    def test_himalayas_is_registered(self):
        self.assertIn("Himalayas", source_registry.registered_sources())

    def test_get_scraper_returns_himalayas(self):
        source = _source()
        scraper = source_registry.get_scraper(source)
        self.assertIsInstance(scraper, HimalayasScraper)

    def test_prohibited_source_is_refused(self):
        source = _source(name="Merojob", permission="Prohibited", enabled=False)
        with self.assertRaises(SourceNotCollectable):
            source_registry.get_scraper(source)

    def test_permission_required_source_is_refused(self):
        source = _source(name="JobsNepal", permission="Permission required", enabled=False)
        with self.assertRaises(SourceNotCollectable):
            source_registry.get_scraper(source)

    def test_disabled_source_is_refused(self):
        source = _source(enabled=False)
        with self.assertRaises(SourceDisabled):
            source_registry.get_scraper(source)

    def test_unknown_source_name_is_refused(self):
        source = _source(name="NoSuchSource")
        with self.assertRaises(SourceNotRegistered):
            source_registry.get_scraper(source)


class ValidationTests(TestCase):
    def setUp(self):
        self.scraper = FakeScraper(_source(), [])
        self.scraper.request_delay = 0

    def test_valid_job_passes(self):
        self.scraper.validate_job(self.scraper.normalize_job(_raw_job()))

    def test_normalize_job_keeps_lalitpur_and_bhaktapur_separate(self):
        # Lalitpur/Bhaktapur are their own cities now, NOT merged
        # into Kathmandu; the original text is preserved.
        data = self.scraper.normalize_job(_raw_job(location="Lalitpur"))
        self.assertEqual(data["location"], "Lalitpur")
        self.assertEqual(data["original_location"], "Lalitpur")
        data = self.scraper.normalize_job(_raw_job(location="Bhaktapur, Nepal"))
        self.assertEqual(data["location"], "Bhaktapur")
        data = self.scraper.normalize_job(_raw_job(location="Pokhara"))
        self.assertEqual(data["location"], "Pokhara")

    def test_missing_title_fails(self):
        data = _raw_job(title="  ")
        with self.assertRaises(InvalidJobError):
            self.scraper.validate_job(data)

    def test_missing_company_fails(self):
        data = _raw_job(company_name="")
        with self.assertRaises(InvalidJobError):
            self.scraper.validate_job(data)

    def test_unsafe_url_scheme_fails(self):
        data = _raw_job(application_url="javascript:alert(1)")
        with self.assertRaises(InvalidJobError):
            self.scraper.validate_job(data)

    def test_future_posted_date_fails(self):
        data = _raw_job(posted_date=date(2999, 1, 1))
        with self.assertRaises(InvalidJobError):
            self.scraper.validate_job(data)

    def test_inverted_salary_fails(self):
        data = _raw_job(salary_min=5000, salary_max=1000)
        with self.assertRaises(InvalidJobError):
            self.scraper.validate_job(data)


class CollectFlowTests(TestCase):
    def test_collect_creates_jobs_and_logs(self):
        source = _source()
        scraper = FakeScraper(source, [_raw_job(), _raw_job(
            title="React Developer",
            source_job_id="test-2",
            original_job_url="https://example.com/jobs/2",
            application_url="https://example.com/jobs/2",
        )])
        result = scraper.collect()
        self.assertEqual(result["status"], "success")
        self.assertEqual(result["jobs_found"], 2)
        self.assertEqual(result["jobs_added"], 2)
        self.assertEqual(Job.objects.count(), 2)
        log = ScraperLog.objects.get(source=source)
        self.assertEqual(log.status, "success")
        self.assertEqual(log.jobs_added, 2)
        source.refresh_from_db()
        self.assertEqual(source.total_jobs_added, 2)
        self.assertIsNotNone(source.last_successful_sync)

    def test_second_run_updates_instead_of_duplicating(self):
        source = _source()
        first = FakeScraper(source, [_raw_job()])
        first.collect()
        second = FakeScraper(source, [_raw_job()])
        result = second.collect()
        self.assertEqual(result["jobs_added"], 0)
        self.assertEqual(result["duplicates_found"], 1)
        self.assertEqual(Job.objects.count(), 1)

    def test_invalid_listing_is_skipped_not_fatal(self):
        source = _source()
        scraper = FakeScraper(source, [
            _raw_job(),
            _raw_job(title="", source_job_id="bad-1",
                     original_job_url="https://example.com/jobs/bad"),
        ])
        result = scraper.collect()
        self.assertEqual(result["status"], "partial")
        self.assertEqual(result["jobs_added"], 1)
        self.assertEqual(result["errors"], 1)
        self.assertEqual(Job.objects.count(), 1)

    def test_dry_run_writes_nothing(self):
        source = _source()
        scraper = FakeScraper(source, [_raw_job()], dry_run=True)
        result = scraper.collect()
        self.assertEqual(result["jobs_found"], 1)
        self.assertEqual(Job.objects.count(), 0)
        self.assertEqual(ScraperLog.objects.count(), 0)
        source.refresh_from_db()
        self.assertEqual(source.total_jobs_found, 0)

    def test_prohibited_source_collect_is_skipped(self):
        source = _source(permission="Prohibited", enabled=False)
        scraper = FakeScraper(source, [_raw_job()])
        result = scraper.collect()
        self.assertEqual(result["status"], "skipped")
        self.assertEqual(Job.objects.count(), 0)


class BlockedHandlingTests(TestCase):
    def _blocked_response(self, status):
        response = Mock()
        response.status_code = status
        response.headers = {}
        return response

    def test_403_blocks_and_disables_source(self):
        source = _source()
        scraper = HimalayasScraper(source)
        scraper.request_delay = 0
        scraper.session = Mock()
        scraper.session.get.return_value = self._blocked_response(403)
        result = scraper.collect()
        self.assertEqual(result["status"], "blocked")
        source.refresh_from_db()
        self.assertFalse(source.is_enabled)
        self.assertIn("403", source.last_error)
        log = ScraperLog.objects.get(source=source)
        self.assertEqual(log.status, "blocked")

    def test_429_is_blocked_not_retried(self):
        source = _source()
        scraper = HimalayasScraper(source)
        scraper.request_delay = 0
        scraper.session = Mock()
        scraper.session.get.return_value = self._blocked_response(429)
        with self.assertRaises(BlockedError):
            scraper._get("https://himalayas.app/jobs/api")
        self.assertEqual(scraper.session.get.call_count, 1)

    def test_transient_500_is_retried_once(self):
        source = _source()
        scraper = HimalayasScraper(source)
        scraper.request_delay = 0
        ok = Mock()
        ok.status_code = 200
        ok.json.return_value = {"jobs": []}
        scraper.session = Mock()
        scraper.session.get.side_effect = [
            self._blocked_response(500),
            ok,
        ]
        payload = scraper._get("https://himalayas.app/jobs/api")
        self.assertEqual(payload, {"jobs": []})
        self.assertEqual(scraper.session.get.call_count, 2)

    def test_persistent_500_fails_the_run(self):
        source = _source()
        scraper = HimalayasScraper(source)
        scraper.request_delay = 0
        scraper.session = Mock()
        scraper.session.get.return_value = self._blocked_response(500)
        result = scraper.collect()
        self.assertEqual(result["status"], "failed")
        self.assertEqual(result["errors"], 1)
