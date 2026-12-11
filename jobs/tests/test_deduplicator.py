"""Tests for scrapers/deduplicator.py — needs the database."""

from datetime import date

from django.test import TestCase

from jobs.models import Job
from scrapers import deduplicator


def _job(**overrides):
    data = {
        "title": "Python Developer",
        "company_name": "Acme Labs",
        "normalized_title": "python developer",
        "location": "Remote — Worldwide",
        "source_name": "Himalayas",
        "source_job_id": "guid-1",
        "original_job_url": "https://himalayas.app/jobs/python-developer-acme",
        "posted_date": date(2025, 12, 4),
    }
    data.update(overrides)
    return Job.objects.create(**data)


def _data(**overrides):
    data = {
        "title": "Python Developer",
        "company_name": "Acme Labs",
        "normalized_title": "python developer",
        "location": "Remote — Worldwide",
        "source_name": "Himalayas",
        "source_job_id": "guid-1",
        "original_job_url": "https://himalayas.app/jobs/python-developer-acme",
        "posted_date": date(2025, 12, 4),
    }
    data.update(overrides)
    return data


class CanonicalUrlTests(TestCase):
    def test_strips_tracking_and_fragment(self):
        self.assertEqual(
            deduplicator.canonical_url(
                "https://example.com/jobs/1/?utm_source=x&utm_medium=y#top"
            ),
            "https://example.com/jobs/1",
        )

    def test_lowercases_host_and_strips_trailing_slash(self):
        self.assertEqual(
            deduplicator.canonical_url("HTTPS://Example.COM/jobs/1/"),
            "https://example.com/jobs/1",
        )

    def test_none_and_empty(self):
        self.assertIsNone(deduplicator.canonical_url(None))
        self.assertIsNone(deduplicator.canonical_url(""))


class ExactUrlTests(TestCase):
    def test_same_url_is_duplicate(self):
        job = _job()
        found, kind = deduplicator.find_duplicate(_data(), "Himalayas")
        self.assertEqual((found, kind), (job, "url"))

    def test_same_url_different_form_is_duplicate(self):
        job = _job()
        found, kind = deduplicator.find_duplicate(
            _data(original_job_url="https://himalayas.app/jobs/python-developer-acme/?utm_source=mail"),
            "Himalayas",
        )
        self.assertEqual((found, kind), (job, "url"))


class SourceIdTests(TestCase):
    def test_same_source_id_is_duplicate(self):
        job = _job()
        found, kind = deduplicator.find_duplicate(
            _data(original_job_url="https://himalayas.app/jobs/other-slug"),
            "Himalayas",
        )
        self.assertEqual((found, kind), (job, "source_id"))


class FuzzyTests(TestCase):
    def test_same_title_company_location_close_date_is_duplicate(self):
        job = _job()
        found, kind = deduplicator.find_duplicate(
            _data(
                original_job_url="https://himalayas.app/jobs/python-dev-acme-2",
                source_job_id="guid-2",
                posted_date=date(2025, 12, 6),
            ),
            "Himalayas",
        )
        self.assertEqual((found, kind), (job, "fuzzy"))

    def test_different_company_is_not_duplicate(self):
        _job()
        found, kind = deduplicator.find_duplicate(
            _data(
                company_name="Other Corp",
                original_job_url="https://himalayas.app/jobs/python-dev-other",
                source_job_id="guid-9",
            ),
            "Himalayas",
        )
        self.assertEqual((found, kind), (None, None))

    def test_different_location_is_not_duplicate(self):
        _job()
        found, kind = deduplicator.find_duplicate(
            _data(
                location="Remote — United States",
                original_job_url="https://himalayas.app/jobs/python-dev-us",
                source_job_id="guid-9",
            ),
            "Himalayas",
        )
        self.assertEqual((found, kind), (None, None))

    def test_posted_dates_far_apart_are_not_duplicates(self):
        _job()
        found, kind = deduplicator.find_duplicate(
            _data(
                original_job_url="https://himalayas.app/jobs/python-dev-later",
                source_job_id="guid-9",
                posted_date=date(2026, 2, 1),
            ),
            "Himalayas",
        )
        self.assertEqual((found, kind), (None, None))

    def test_title_alone_never_merges(self):
        _job()
        found, kind = deduplicator.find_duplicate(
            _data(
                company_name="Totally Different LLC",
                location="Kathmandu",
                original_job_url="https://himalayas.app/jobs/python-dev-x",
                source_job_id="guid-9",
                posted_date=date(2025, 12, 4),
            ),
            "Himalayas",
        )
        self.assertEqual((found, kind), (None, None))


class CrossSourceTests(TestCase):
    def test_cross_source_link_is_recorded_once(self):
        job = _job()
        data = _data(
            source_name="Remote OK",
            source_job_id="remote-ok-55",
            original_job_url="https://remoteok.com/jobs/python-dev-acme",
        )
        found, kind = deduplicator.find_duplicate(data, "Remote OK")
        self.assertEqual((found, kind), (job, "fuzzy"))
        self.assertTrue(deduplicator.record_cross_source_link(job, data, "Remote OK"))
        job.refresh_from_db()
        self.assertEqual(len(job.other_source_links), 1)
        self.assertEqual(job.other_source_links[0]["source"], "Remote OK")
        # A second sighting does not add the link again.
        self.assertFalse(deduplicator.record_cross_source_link(job, data, "Remote OK"))
        job.refresh_from_db()
        self.assertEqual(len(job.other_source_links), 1)
