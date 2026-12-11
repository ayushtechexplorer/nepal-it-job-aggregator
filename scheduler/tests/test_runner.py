"""Tests for the scheduler runner (Phase 6).

Network is always mocked — a FakeScraper stands in for the real
Himalayas collector, so these tests prove the scheduling, locking,
and expiry wiring without hitting any live site.
"""

from datetime import date, timedelta
from unittest import mock

from django.test import TestCase
from django.utils import timezone

from jobs.models import Job, Source
from jobs.tests.test_scrapers import FakeScraper, _raw_job, _source
from scheduler import locks, runner


class HimalayasFake(FakeScraper):
    """FakeScraper under the Himalayas name (so saved rows match the
    source the sweep filters on)."""

    source_name = "Himalayas"


def _job(source_name="Himalayas", job_id="test-1", **overrides):
    data = {
        "title": "Python Developer",
        "company_name": "Acme Labs",
        "source_name": source_name,
        "source_job_id": job_id,
        "original_job_url": f"https://example.com/jobs/{job_id}",
        "application_url": f"https://example.com/jobs/{job_id}",
    }
    data.update(overrides)
    return Job.objects.create(**data)


def _payload(job_id="test-1", **overrides):
    return _raw_job(
        source_job_id=job_id,
        original_job_url=f"https://example.com/jobs/{job_id}",
        application_url=f"https://example.com/jobs/{job_id}",
        **overrides,
    )


class RunSourceTests(TestCase):
    def _run_with_fake(self, source, fake):
        with mock.patch(
            "scrapers.source_registry.get_scraper", return_value=fake
        ):
            return runner.run_source(source.pk)

    def test_success_collects_and_records_next_run(self):
        source = _source()
        fake = HimalayasFake(source, [_payload()])
        outcome = self._run_with_fake(source, fake)
        self.assertEqual(outcome["status"], "success")
        self.assertEqual(outcome["result"]["jobs_added"], 1)
        self.assertEqual(Job.objects.count(), 1)
        source.refresh_from_db()
        self.assertIsNotNone(source.last_successful_sync)
        self.assertIsNotNone(source.next_scheduled_sync)
        expected = timezone.now() + timedelta(minutes=60)
        self.assertLess(
            abs((source.next_scheduled_sync - expected).total_seconds()), 120
        )
        # The lock is released again after the run.
        self.assertFalse(locks.is_syncing(source))

    def test_lock_held_means_skipped(self):
        source = _source()
        fake = HimalayasFake(source, [_payload()])
        self.assertTrue(locks.acquire_sync_lock(source))
        try:
            outcome = self._run_with_fake(source, fake)
        finally:
            locks.release_sync_lock(source)
        self.assertEqual(outcome["status"], "skipped")
        self.assertIn("already running", outcome["reason"])
        self.assertEqual(Job.objects.count(), 0)

    def test_disabled_source_is_skipped(self):
        source = _source(enabled=False)
        fake = HimalayasFake(source, [_payload()])
        outcome = self._run_with_fake(source, fake)
        self.assertEqual(outcome["status"], "skipped")
        self.assertEqual(Job.objects.count(), 0)

    def test_failed_run_does_not_expire_jobs(self):
        source = _source()
        job = _job(deadline=date.today() + timedelta(days=5))
        Job.objects.filter(pk=job.pk).update(
            deadline=date.today() - timedelta(days=1)
        )
        job.refresh_from_db()
        self.assertFalse(job.is_expired)  # .update() bypasses save()

        class ExplodingScraper(HimalayasFake):
            def fetch_jobs(self):
                import requests

                raise requests.ConnectionError("network is down")

        outcome = self._run_with_fake(source, ExplodingScraper(source, []))
        self.assertEqual(outcome["status"], "failed")
        job.refresh_from_db()
        self.assertFalse(job.is_expired)  # a failed run expires nothing
        source.refresh_from_db()
        self.assertTrue(source.is_enabled)  # and does not disable the source
        self.assertFalse(locks.is_syncing(source))

    def test_complete_run_sweeps_disappeared_jobs(self):
        source = _source()
        gone = _job(job_id="gone-1")
        Job.objects.filter(pk=gone.pk).update(
            last_seen_at=timezone.now() - timedelta(days=2),
            missed_checks=2,
        )
        seen = _job(job_id="seen-1")
        Job.objects.filter(pk=seen.pk).update(
            last_seen_at=timezone.now() - timedelta(days=2),
            missed_checks=2,
        )
        fake = HimalayasFake(source, [_payload(job_id="seen-1")])
        fake._fetch_complete = True
        outcome = self._run_with_fake(source, fake)
        self.assertEqual(outcome["status"], "success")
        self.assertEqual(outcome["expiry"]["sweep"]["deactivated"], 1)
        gone.refresh_from_db()
        self.assertFalse(gone.is_active)
        self.assertEqual(gone.missed_checks, 3)
        seen.refresh_from_db()
        self.assertTrue(seen.is_active)
        self.assertEqual(seen.missed_checks, 0)

    def test_incomplete_run_does_not_sweep(self):
        source = _source()
        gone = _job(job_id="gone-1")
        Job.objects.filter(pk=gone.pk).update(
            last_seen_at=timezone.now() - timedelta(days=2),
            missed_checks=2,
        )
        fake = HimalayasFake(source, [_payload(job_id="other-1")])
        # _fetch_complete stays False: a bounded page walk cannot prove
        # a listing is gone.
        outcome = self._run_with_fake(source, fake)
        self.assertNotIn("sweep", outcome["expiry"])
        gone.refresh_from_db()
        self.assertEqual(gone.missed_checks, 2)
        self.assertTrue(gone.is_active)

    def test_successful_run_applies_deadline_expiry(self):
        source = _source()
        job = _job(job_id="exp-1", deadline=date.today() + timedelta(days=5))
        Job.objects.filter(pk=job.pk).update(
            deadline=date.today() - timedelta(days=1)
        )
        fake = HimalayasFake(source, [_payload(job_id="other-1")])
        outcome = self._run_with_fake(source, fake)
        self.assertEqual(outcome["expiry"]["deadline_changed"], 1)
        job.refresh_from_db()
        self.assertTrue(job.is_expired)


class RunAllOnceTests(TestCase):
    def test_runs_only_enabled_collectable_sources(self):
        himalayas = _source()
        _source(name="Merojob", permission="Prohibited", enabled=False)
        _source(name="Jobicy", permission="Authorized", enabled=False)
        fake = HimalayasFake(himalayas, [_payload()])
        with mock.patch(
            "scrapers.source_registry.get_scraper", return_value=fake
        ):
            results = runner.run_all_once()
        self.assertEqual(list(results), ["Himalayas"])
        self.assertEqual(Job.objects.count(), 1)

    def test_source_filter(self):
        himalayas = _source()
        fake = HimalayasFake(himalayas, [_payload()])
        with mock.patch(
            "scrapers.source_registry.get_scraper", return_value=fake
        ):
            results = runner.run_all_once(source_name="himalayas")
        self.assertEqual(list(results), ["Himalayas"])
        with mock.patch(
            "scrapers.source_registry.get_scraper", return_value=fake
        ):
            self.assertEqual(runner.run_all_once(source_name="nope"), {})


class BuildSchedulerTests(TestCase):
    def test_jobs_built_for_collectable_sources_only(self):
        himalayas = _source()
        _source(name="Merojob", permission="Prohibited", enabled=False)
        _source(name="Jobicy", permission="Authorized", enabled=False)
        scheduler = runner.build_scheduler()
        try:
            ids = {job.id for job in scheduler.get_jobs()}
            self.assertIn(f"collect-{himalayas.pk}", ids)
            self.assertIn("reconcile", ids)
            self.assertEqual(len(ids), 2)
            himalayas.refresh_from_db()
            self.assertIsNotNone(himalayas.next_scheduled_sync)
        finally:
            if scheduler.running:
                scheduler.shutdown(wait=False)

    def test_reconcile_adds_removes_and_reschedules(self):
        source = _source()
        scheduler = runner.build_scheduler()
        try:
            job_id = f"collect-{source.pk}"
            self.assertIsNotNone(scheduler.get_job(job_id))
            # Disable -> reconcile removes the job.
            Source.objects.filter(pk=source.pk).update(is_enabled=False)
            runner.reconcile_jobs(scheduler)
            self.assertIsNone(scheduler.get_job(job_id))
            # Re-enable -> reconcile adds it back.
            Source.objects.filter(pk=source.pk).update(is_enabled=True)
            runner.reconcile_jobs(scheduler)
            self.assertIsNotNone(scheduler.get_job(job_id))
            # Interval change -> reconcile reschedules.
            Source.objects.filter(pk=source.pk).update(collection_interval=120)
            runner.reconcile_jobs(scheduler)
            job = scheduler.get_job(job_id)
            self.assertEqual(job.trigger.interval.total_seconds(), 120 * 60)
        finally:
            if scheduler.running:
                scheduler.shutdown(wait=False)

    def test_reconcile_applies_deadline_expiry(self):
        _source()
        job = _job(deadline=date.today() + timedelta(days=5))
        Job.objects.filter(pk=job.pk).update(
            deadline=date.today() - timedelta(days=1)
        )
        scheduler = runner.build_scheduler()
        try:
            result = runner.reconcile_jobs(scheduler)
            self.assertEqual(result["deadline_changed"], 1)
            job.refresh_from_db()
            self.assertTrue(job.is_expired)
        finally:
            if scheduler.running:
                scheduler.shutdown(wait=False)
