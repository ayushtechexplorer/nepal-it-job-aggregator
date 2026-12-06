"""Tests for the Phase 6 expiration rules (master prompt §12).

No network is used. Jobs are created directly; the deadline sweep
and the disappeared-listing sweep are exercised through the real
functions in scheduler.expiry.
"""

from datetime import date, timedelta

from django.test import TestCase
from django.utils import timezone

from jobs.models import Application, Job, Source
from scheduler import expiry


def _source(**overrides):
    data = {
        "source_name": "Himalayas",
        "base_url": "https://himalayas.app/",
        "source_type": "official_api",
        "collection_method": "test",
        "permission_status": "Authorized",
        "is_enabled": True,
    }
    data.update(overrides)
    return Source.objects.create(**data)


def _job(source_name="Himalayas", **overrides):
    data = {
        "title": "Python Developer",
        "company_name": "Acme Labs",
        "source_name": source_name,
        "source_job_id": "test-1",
        "original_job_url": "https://example.com/jobs/1",
        "application_url": "https://example.com/jobs/1",
    }
    data.update(overrides)
    return Job.objects.create(**data)


class DeadlineExpiryTests(TestCase):
    def test_past_deadline_marks_expired(self):
        job = _job(deadline=date.today() + timedelta(days=5))
        self.assertFalse(job.is_expired)
        Job.objects.filter(pk=job.pk).update(
            deadline=date.today() - timedelta(days=1)
        )
        changed = expiry.apply_deadline_expiry()
        self.assertEqual(changed, 1)
        job.refresh_from_db()
        self.assertTrue(job.is_expired)

    def test_future_deadline_stays_active(self):
        _job(deadline=date.today() + timedelta(days=30))
        self.assertEqual(expiry.apply_deadline_expiry(), 0)

    def test_no_deadline_never_expires(self):
        _job(deadline=None)
        self.assertEqual(expiry.apply_deadline_expiry(), 0)

    def test_extended_deadline_un_expires(self):
        job = _job(deadline=date.today() - timedelta(days=1))
        self.assertTrue(job.is_expired)  # set on save by the model
        Job.objects.filter(pk=job.pk).update(
            deadline=date.today() + timedelta(days=10)
        )
        self.assertEqual(expiry.apply_deadline_expiry(), 1)
        job.refresh_from_db()
        self.assertFalse(job.is_expired)

    def test_application_survives_job_expiry(self):
        job = _job(deadline=date.today() + timedelta(days=5))
        application = Application.objects.create(
            job=job, application_status="Applied"
        )
        Job.objects.filter(pk=job.pk).update(
            deadline=date.today() - timedelta(days=1)
        )
        expiry.apply_deadline_expiry()
        job.refresh_from_db()
        self.assertTrue(job.is_expired)
        self.assertTrue(
            Application.objects.filter(pk=application.pk).exists()
        )


class DisappearedSweepTests(TestCase):
    def setUp(self):
        self.source = _source()
        self.now = timezone.now()
        self.run_started = self.now - timedelta(minutes=5)

    def _seen_job(self, job_id, **overrides):
        overrides.setdefault(
            "original_job_url", f"https://example.com/jobs/{job_id}"
        )
        overrides.setdefault(
            "application_url", f"https://example.com/jobs/{job_id}"
        )
        job = _job(source_job_id=job_id, **overrides)
        Job.objects.filter(pk=job.pk).update(last_seen_at=self.now)
        return job

    def _unseen_job(self, job_id, missed=0, **overrides):
        overrides.setdefault(
            "original_job_url", f"https://example.com/jobs/{job_id}"
        )
        overrides.setdefault(
            "application_url", f"https://example.com/jobs/{job_id}"
        )
        job = _job(source_job_id=job_id, **overrides)
        Job.objects.filter(pk=job.pk).update(
            last_seen_at=self.now - timedelta(days=2),
            missed_checks=missed,
        )
        return job

    def test_unseen_job_counter_increments(self):
        job = self._unseen_job("gone-1")
        result = expiry.apply_disappeared_sweep(
            self.source, self.run_started, threshold=3
        )
        self.assertEqual(result["missed_incremented"], 1)
        self.assertEqual(result["deactivated"], 0)
        job.refresh_from_db()
        self.assertEqual(job.missed_checks, 1)
        self.assertTrue(job.is_active)

    def test_threshold_deactivates(self):
        job = self._unseen_job("gone-1", missed=2)
        result = expiry.apply_disappeared_sweep(
            self.source, self.run_started, threshold=3
        )
        self.assertEqual(result["deactivated"], 1)
        job.refresh_from_db()
        self.assertEqual(job.missed_checks, 3)
        self.assertFalse(job.is_active)

    def test_seen_job_resets_counter(self):
        job = self._seen_job("seen-1")
        Job.objects.filter(pk=job.pk).update(missed_checks=2)
        result = expiry.apply_disappeared_sweep(
            self.source, self.run_started, threshold=3
        )
        self.assertEqual(result["seen_reset"], 1)
        job.refresh_from_db()
        self.assertEqual(job.missed_checks, 0)
        self.assertTrue(job.is_active)

    def test_inactive_jobs_are_left_alone(self):
        job = self._unseen_job("gone-1", missed=5)
        Job.objects.filter(pk=job.pk).update(is_active=False)
        result = expiry.apply_disappeared_sweep(
            self.source, self.run_started, threshold=3
        )
        self.assertEqual(result["missed_incremented"], 0)
        self.assertEqual(result["deactivated"], 0)
        job.refresh_from_db()
        self.assertEqual(job.missed_checks, 5)

    def test_other_sources_are_untouched(self):
        job = self._unseen_job("gone-1", missed=2)
        Job.objects.filter(pk=job.pk).update(source_name="Remote OK")
        result = expiry.apply_disappeared_sweep(
            self.source, self.run_started, threshold=3
        )
        self.assertEqual(result["missed_incremented"], 0)
        job.refresh_from_db()
        self.assertEqual(job.missed_checks, 2)
        self.assertTrue(job.is_active)
