"""API manual sync vs scheduler overlap (Phase 6).

When a collection is already running for a source (the scheduler
holds the lock), POST /api/sources/{id}/sync/ must answer 202
"already running" instead of starting a second collection.
TransactionTestCase: the worker thread's rows and the lock flag must
be visible across the test/request threads.
"""

import json
from pathlib import Path
from unittest import mock

from django.test import TransactionTestCase
from rest_framework.test import APIClient

from jobs.models import Job
from jobs.tests.test_scrapers import _source
from scheduler import locks
from scrapers.sources.himalayas import HimalayasScraper

FIXTURE_PATH = (
    Path(__file__).resolve().parents[2]
    / "jobs"
    / "tests"
    / "fixtures"
    / "himalayas_sample.json"
)


class SyncLockApiTests(TransactionTestCase):
    def setUp(self):
        self.client = APIClient()
        self.source = _source()

    def test_sync_while_scheduler_runs_returns_202(self):
        self.assertTrue(locks.acquire_sync_lock(self.source))
        try:
            response = self.client.post(
                f"/api/sources/{self.source.id}/sync/"
            )
        finally:
            locks.release_sync_lock(self.source)
        self.assertEqual(response.status_code, 202)
        self.assertIn("already running", response.json()["detail"])
        self.assertEqual(Job.objects.count(), 0)

    def test_sync_after_lock_release_collects(self):
        with open(FIXTURE_PATH, encoding="utf-8") as handle:
            envelope = json.load(handle)
        with mock.patch.object(
            HimalayasScraper,
            "_get",
            side_effect=[envelope, {"jobs": []}],
        ):
            response = self.client.post(
                f"/api/sources/{self.source.id}/sync/"
            )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["jobs_added"], 2)
        self.assertFalse(locks.is_syncing(self.source))
