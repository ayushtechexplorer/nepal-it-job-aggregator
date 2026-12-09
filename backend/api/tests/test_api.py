"""API tests for Phase 4 — every endpoint, with DRF's test client.

No live site is hit anywhere here. All jobs are created in the tests
themselves; the one sync test that runs the real collector mocks the
Himalayas HTTP layer with the saved fixture.
"""

import json
from datetime import timedelta
from pathlib import Path
from unittest import mock

from django.test import TestCase, TransactionTestCase
from django.utils import timezone
from rest_framework.test import APIClient

from jobs.models import (
    NEPALI_SOURCE_NAMES,
    Application,
    ApplicationStatus,
    Job,
    JobCategory,
    SavedJob,
    ScraperLog,
    ScraperLogStatus,
    Source,
    WorkArrangement,
)
from scrapers import source_registry
from scrapers.sources.himalayas import HimalayasScraper

FIXTURE_PATH = (
    Path(__file__).resolve().parent.parent.parent
    / "jobs"
    / "tests"
    / "fixtures"
    / "himalayas_sample.json"
)


def make_source(name="Himalayas", **kwargs):
    defaults = {
        "source_name": name,
        "base_url": "https://himalayas.app/",
        "source_type": "official_api",
        "collection_method": "Himalayas JSON API",
        "permission_status": "Authorized",
        "is_enabled": True,
    }
    defaults.update(kwargs)
    return Source.objects.create(**defaults)


def make_job(**kwargs):
    defaults = {
        "title": "Python Developer Intern",
        "company_name": "Example Tech",
        "job_category": "Software Development",
        "job_type": "internship",
        "experience_level": "Internship",
        "location": "Remote — Nepal",
        "work_arrangement": "Remote",
        "description": "Python and Django web work for beginners.",
        "requirements": "Python, Django",
        "required_skills": ["Python", "Django"],
        "source_name": "Himalayas",
        "application_url": "https://example.com/apply/1",
        "original_job_url": "https://example.com/jobs/1",
    }
    defaults.update(kwargs)
    return Job.objects.create(**defaults)


class ApiTestData(TestCase):
    """Shared fixture jobs. Dates are relative to today so the suite
    stays green whenever it runs."""

    @classmethod
    def setUpTestData(cls):
        cls.today = timezone.localdate()
        cls.source = make_source()
        cls.prohibited = make_source(
            name="Merojob",
            base_url="https://merojob.com/",
            source_type="public_page",
            collection_method="—",
            permission_status="Prohibited",
            is_enabled=False,
        )
        cls.disabled = make_source(
            name="Jobicy",
            base_url="https://jobicy.com/",
            source_type="official_api",
            collection_method="Jobicy JSON API",
            permission_status="Authorized",
            is_enabled=False,
        )
        cls.unregistered = make_source(
            name="NoSuchSource",
            base_url="https://example.com/",
            source_type="official_api",
            collection_method="—",
            permission_status="Authorized",
            is_enabled=True,
        )
        t = cls.today
        cls.job_intern = make_job(
            title="Python Developer Intern",
            job_category="Software Development",
            job_type="internship",
            experience_level="Internship",
            location="Remote — Nepal",
            work_arrangement="Remote",
            description="Python and Django web work for beginners.",
            requirements="Python, Django",
            required_skills=["Python", "Django"],
            posted_date=t - timedelta(days=5),
            deadline=t + timedelta(days=10),
            source_job_id="job-1",
            original_job_url="https://example.com/jobs/1",
            application_url="https://example.com/apply/1",
        )
        cls.job_django = make_job(
            title="Django Developer",
            job_category="Software Development",
            job_type="full-time",
            experience_level="Mid-level",
            location="Remote — Worldwide",
            work_arrangement="Remote",
            description="Django and Python backend work.",
            requirements="Django, Python, REST APIs",
            required_skills=["Django", "Python"],
            posted_date=t - timedelta(days=3),
            deadline=t + timedelta(days=25),
            source_job_id="job-2",
            original_job_url="https://example.com/jobs/2",
            application_url="https://example.com/apply/2",
        )
        cls.job_react = make_job(
            title="React Frontend Developer",
            job_category="Software Development",
            job_type="full-time",
            experience_level="Junior",
            location="Kathmandu",
            work_arrangement="On-site",
            description="Build user interfaces with React.",
            requirements="React, JavaScript",
            required_skills=["React", "JavaScript"],
            posted_date=t - timedelta(days=16),
            deadline=t + timedelta(days=4),
            source_job_id="job-3",
            original_job_url="https://example.com/jobs/3",
            application_url="https://example.com/apply/3",
        )
        cls.job_data = make_job(
            title="Senior Data Scientist",
            job_category="AI & Data",
            job_type="full-time",
            experience_level="Senior",
            location="Remote — Worldwide",
            work_arrangement="Remote",
            description="Python, machine learning and data analysis.",
            requirements="Python, statistics",
            required_skills=["Python", "Machine Learning"],
            posted_date=t - timedelta(days=1),
            deadline=None,
            source_job_id="job-4",
            original_job_url="https://example.com/jobs/4",
            application_url="https://example.com/apply/4",
        )
        cls.job_qa = make_job(
            title="QA Engineer",
            job_category="QA & Testing",
            job_type="full-time",
            experience_level="Entry-level",
            location="Lalitpur",
            work_arrangement="Hybrid",
            description="Test software and report bugs.",
            requirements="Testing basics",
            required_skills=["Testing"],
            posted_date=t - timedelta(days=4),
            deadline=t - timedelta(days=1),  # expired on save
            source_job_id="job-5",
            original_job_url="https://example.com/jobs/5",
            application_url="https://example.com/apply/5",
        )
        cls.job_py_eng = make_job(
            title="Junior Python Engineer",
            job_category="Software Development",
            job_type="full-time",
            experience_level="Junior",
            location="Remote — Nepal",
            work_arrangement="Remote",
            description="Write Python APIs and services.",
            requirements="Python",
            required_skills=["Python"],
            posted_date=t - timedelta(days=2),
            deadline=t + timedelta(days=28),
            source_job_id="job-6",
            original_job_url="https://example.com/jobs/6",
            application_url="https://example.com/apply/6",
        )
        cls.job_designer = make_job(
            title="Graphic Designer",
            job_category="UI/UX & Graphic Design",
            job_type="full-time",
            experience_level="Fresher",
            location="Pokhara",
            work_arrangement="On-site",
            description="Design posters and brand assets.",
            requirements="Figma",
            required_skills=["Figma"],
            posted_date=t - timedelta(days=21),
            deadline=None,
            source_job_id="job-7",
            original_job_url="https://example.com/jobs/7",
            application_url="https://example.com/apply/7",
        )
        cls.job_old = make_job(
            title="Old Backend Developer",
            job_category="Software Development",
            job_type="full-time",
            experience_level="Experienced",
            location="Butwal",
            work_arrangement="On-site",
            description="Legacy systems maintenance.",
            requirements="Java",
            required_skills=["Java"],
            posted_date=t - timedelta(days=30),
            deadline=None,
            source_job_id="job-8",
            original_job_url="https://example.com/jobs/8",
            application_url="https://example.com/apply/8",
            is_active=False,
        )

    def setUp(self):
        self.client = APIClient()

    def _ids(self, response):
        return [row["id"] for row in response.json()["results"]]


class JobListTests(ApiTestData):
    def test_list_returns_visible_jobs_paginated(self):
        response = self.client.get("/api/jobs/")
        self.assertEqual(response.status_code, 200)
        data = response.json()
        # 8 jobs created; the expired QA job and the inactive old job
        # are hidden by default.
        self.assertEqual(data["count"], 6)
        self.assertEqual(len(data["results"]), 6)
        self.assertIsNone(data["next"])

    def test_page_size_param_and_cap(self):
        response = self.client.get("/api/jobs/", {"page_size": 2})
        self.assertEqual(len(response.json()["results"]), 2)
        self.assertIsNotNone(response.json()["next"])
        # The cap: ask for 500, get at most 100.
        Job.objects.bulk_create(
            [
                Job(
                    title=f"Bulk Job {n}",
                    company_name="Bulk Co",
                    source_name="Himalayas",
                )
                for n in range(105)
            ]
        )
        response = self.client.get("/api/jobs/", {"page_size": 500})
        self.assertEqual(len(response.json()["results"]), 100)
        self.assertEqual(response.json()["count"], 111)

    def test_filter_category(self):
        response = self.client.get(
            "/api/jobs/", {"category": "Software Development"}
        )
        self.assertEqual(
            self._ids(response),
            [
                self.job_py_eng.id,
                self.job_django.id,
                self.job_intern.id,
                self.job_react.id,
            ],
        )

    def test_filter_experience_level(self):
        response = self.client.get("/api/jobs/", {"experience_level": "Junior"})
        self.assertEqual(
            set(self._ids(response)), {self.job_react.id, self.job_py_eng.id}
        )

    def test_filter_work_arrangement(self):
        response = self.client.get("/api/jobs/", {"work_arrangement": "Remote"})
        self.assertEqual(
            set(self._ids(response)),
            {
                self.job_intern.id,
                self.job_django.id,
                self.job_data.id,
                self.job_py_eng.id,
            },
        )

    def test_filter_job_type(self):
        response = self.client.get("/api/jobs/", {"job_type": "internship"})
        self.assertEqual(self._ids(response), [self.job_intern.id])

    def test_filter_location_is_substring(self):
        response = self.client.get("/api/jobs/", {"location": "nepal"})
        self.assertEqual(
            set(self._ids(response)), {self.job_intern.id, self.job_py_eng.id}
        )

    def test_filter_source_case_insensitive(self):
        response = self.client.get("/api/jobs/", {"source": "himalayas"})
        self.assertEqual(response.json()["count"], 6)

    def test_filter_posted_date_range(self):
        response = self.client.get(
            "/api/jobs/", {"posted_after": str(self.today - timedelta(days=4))}
        )
        self.assertEqual(
            set(self._ids(response)),
            {self.job_django.id, self.job_data.id, self.job_py_eng.id},
        )
        response = self.client.get(
            "/api/jobs/", {"posted_before": str(self.today - timedelta(days=10))}
        )
        self.assertEqual(
            set(self._ids(response)), {self.job_react.id, self.job_designer.id}
        )

    def test_filter_deadline_range(self):
        response = self.client.get(
            "/api/jobs/", {"deadline_before": str(self.today + timedelta(days=10))}
        )
        self.assertEqual(
            set(self._ids(response)), {self.job_react.id, self.job_intern.id}
        )

    def test_multiple_filters_combine(self):
        response = self.client.get(
            "/api/jobs/",
            {
                "category": "Software Development",
                "work_arrangement": "Remote",
                "experience_level": "Junior",
            },
        )
        self.assertEqual(self._ids(response), [self.job_py_eng.id])

    def test_include_expired_and_inactive(self):
        response = self.client.get("/api/jobs/", {"include_expired": "true"})
        self.assertEqual(response.json()["count"], 7)
        response = self.client.get("/api/jobs/", {"include_inactive": "true"})
        self.assertEqual(response.json()["count"], 7)
        response = self.client.get(
            "/api/jobs/", {"include_expired": "true", "include_inactive": "true"}
        )
        self.assertEqual(response.json()["count"], 8)

    def test_sort_newest_oldest_deadline(self):
        response = self.client.get("/api/jobs/", {"sort": "newest"})
        self.assertEqual(self._ids(response)[0], self.job_data.id)
        response = self.client.get("/api/jobs/", {"sort": "oldest"})
        self.assertEqual(self._ids(response)[0], self.job_designer.id)
        response = self.client.get("/api/jobs/", {"sort": "deadline"})
        self.assertEqual(
            self._ids(response)[:4],
            [
                self.job_react.id,
                self.job_intern.id,
                self.job_django.id,
                self.job_py_eng.id,
            ],
        )

    def test_invalid_filter_sort_and_date_are_400(self):
        self.assertEqual(
            self.client.get("/api/jobs/", {"category": "Nope"}).status_code, 400
        )
        self.assertEqual(
            self.client.get("/api/jobs/", {"sort": "random"}).status_code, 400
        )
        self.assertEqual(
            self.client.get(
                "/api/jobs/", {"posted_after": "not-a-date"}
            ).status_code,
            400,
        )
        self.assertEqual(
            self.client.get(
                "/api/jobs/", {"include_expired": "maybe"}
            ).status_code,
            400,
        )

    def test_jobs_are_read_only(self):
        # No endpoint may create or delete jobs.
        self.assertEqual(self.client.post("/api/jobs/", {}).status_code, 405)
        self.assertEqual(
            self.client.delete(f"/api/jobs/{self.job_intern.id}/").status_code,
            405,
        )

    def test_detail_and_404(self):
        response = self.client.get(f"/api/jobs/{self.job_django.id}/")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["title"], "Django Developer")
        # Attribution is carried for the Authorized source.
        self.assertEqual(
            response.json()["attribution"]["text"],
            "Job data provided by Himalayas",
        )
        self.assertEqual(self.client.get("/api/jobs/99999/").status_code, 404)


class JobSearchTests(ApiTestData):
    def test_search_python_developer_ranks_exact_first(self):
        response = self.client.get("/api/jobs/search/", {"q": "Python Developer"})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            self._ids(response),
            [self.job_intern.id, self.job_django.id, self.job_py_eng.id],
        )

    def test_search_single_word(self):
        response = self.client.get("/api/jobs/search/", {"q": "python"})
        self.assertEqual(
            self._ids(response),
            [
                self.job_py_eng.id,
                self.job_intern.id,
                self.job_data.id,
                self.job_django.id,
            ],
        )

    def test_search_does_not_return_unrelated_roles(self):
        response = self.client.get("/api/jobs/search/", {"q": "Python Developer"})
        ids = self._ids(response)
        self.assertNotIn(self.job_designer.id, ids)
        self.assertNotIn(self.job_react.id, ids)
        response = self.client.get("/api/jobs/search/", {"q": "designer"})
        self.assertEqual(self._ids(response), [self.job_designer.id])

    def test_search_no_match_and_missing_q(self):
        response = self.client.get("/api/jobs/search/", {"q": "zzzzzz"})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["count"], 0)
        self.assertEqual(self.client.get("/api/jobs/search/").status_code, 400)
        self.assertEqual(
            self.client.get("/api/jobs/search/", {"q": "  "}).status_code, 400
        )

    def test_search_combines_with_filters(self):
        response = self.client.get(
            "/api/jobs/search/",
            {"q": "python", "experience_level": "Junior"},
        )
        self.assertEqual(self._ids(response), [self.job_py_eng.id])


class JobShortcutTests(ApiTestData):
    def test_recent(self):
        response = self.client.get("/api/jobs/recent/")
        self.assertEqual(response.json()["count"], 6)

    def test_internships(self):
        response = self.client.get("/api/jobs/internships/")
        self.assertEqual(self._ids(response), [self.job_intern.id])

    def test_remote(self):
        response = self.client.get("/api/jobs/remote/")
        self.assertEqual(
            set(self._ids(response)),
            {
                self.job_intern.id,
                self.job_django.id,
                self.job_data.id,
                self.job_py_eng.id,
            },
        )

    def test_fresher(self):
        response = self.client.get("/api/jobs/fresher/")
        self.assertEqual(self._ids(response), [self.job_designer.id])

    def test_expiring_soonest_first(self):
        response = self.client.get("/api/jobs/expiring/")
        self.assertEqual(
            self._ids(response), [self.job_react.id, self.job_intern.id]
        )


class SourceTests(ApiTestData):
    def test_list_and_detail(self):
        response = self.client.get("/api/sources/")
        self.assertEqual(response.json()["count"], 4)
        response = self.client.get(f"/api/sources/{self.source.id}/")
        self.assertEqual(response.json()["source_name"], "Himalayas")
        self.assertEqual(response.json()["permission_status"], "Authorized")
        self.assertEqual(self.client.get("/api/sources/99999/").status_code, 404)

    def test_logs_list_and_filter(self):
        ScraperLog.objects.create(
            source=self.source,
            start_time=timezone.now(),
            finish_time=timezone.now(),
            status="success",
            jobs_found=5,
            jobs_added=3,
        )
        ScraperLog.objects.create(
            source=self.prohibited,
            start_time=timezone.now(),
            finish_time=timezone.now(),
            status="blocked",
            jobs_found=0,
            jobs_added=0,
            error_message="Terms forbid collection.",
        )
        response = self.client.get("/api/sources/logs/")
        self.assertEqual(response.json()["count"], 2)
        response = self.client.get(
            "/api/sources/logs/", {"source": str(self.source.id)}
        )
        self.assertEqual(response.json()["count"], 1)
        response = self.client.get("/api/sources/logs/", {"source": "Himalayas"})
        self.assertEqual(response.json()["count"], 1)

    def test_toggle_disables_and_reenables(self):
        response = self.client.post(f"/api/sources/{self.source.id}/toggle/")
        self.assertEqual(response.status_code, 200)
        self.assertFalse(response.json()["is_enabled"])
        response = self.client.post(f"/api/sources/{self.source.id}/toggle/")
        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.json()["is_enabled"])

    def test_toggle_refuses_prohibited_source(self):
        response = self.client.post(
            f"/api/sources/{self.prohibited.id}/toggle/"
        )
        self.assertEqual(response.status_code, 400)
        self.assertIn("cannot be enabled", response.json()["detail"])
        self.prohibited.refresh_from_db()
        self.assertFalse(self.prohibited.is_enabled)

    def test_toggle_missing_source_is_404(self):
        response = self.client.post("/api/sources/99999/toggle/")
        self.assertEqual(response.status_code, 404)


class SyncTests(ApiTestData):
    def test_sync_refuses_prohibited_source(self):
        response = self.client.post(f"/api/sources/{self.prohibited.id}/sync/")
        self.assertEqual(response.status_code, 400)
        self.assertIn("not permitted", response.json()["detail"])
        self.assertEqual(ScraperLog.objects.count(), 0)

    def test_sync_refuses_disabled_source(self):
        response = self.client.post(f"/api/sources/{self.disabled.id}/sync/")
        self.assertEqual(response.status_code, 400)
        self.assertIn("disabled", response.json()["detail"])

    def test_sync_refuses_unregistered_source(self):
        response = self.client.post(f"/api/sources/{self.unregistered.id}/sync/")
        self.assertEqual(response.status_code, 400)
        self.assertIn("No scraper", response.json()["detail"])

    def test_sync_missing_source_is_404(self):
        self.assertEqual(
            self.client.post("/api/sources/99999/sync/").status_code, 404
        )

    @mock.patch("api.views.trigger_sync")
    def test_sync_success_returns_the_log(self, mock_trigger):
        log = ScraperLog.objects.create(
            source=self.source,
            start_time=timezone.now(),
            finish_time=timezone.now(),
            status="success",
            jobs_found=5,
            jobs_added=3,
            duplicates_found=2,
        )
        mock_trigger.return_value = log
        response = self.client.post(f"/api/sources/{self.source.id}/sync/")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["status"], "success")
        self.assertEqual(response.json()["jobs_added"], 3)
        mock_trigger.assert_called_once()


class SyncRealCollectTests(TransactionTestCase):
    """The full sync path with the real collector; only the HTTP layer
    is mocked (saved fixture). TransactionTestCase so the worker thread's
    committed rows are visible to the request thread."""

    def setUp(self):
        self.client = APIClient()
        self.source = make_source()

    def test_sync_runs_the_real_collector(self):
        with open(FIXTURE_PATH, encoding="utf-8") as handle:
            envelope = json.load(handle)
        with mock.patch.object(
            HimalayasScraper,
            "_get",
            side_effect=[envelope, {"jobs": []}],
        ):
            response = self.client.post(f"/api/sources/{self.source.id}/sync/")
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertEqual(data["status"], "success")
        # The fixture holds 4 raw jobs; fetch_jobs only returns the 2
        # that pass the IT + Nepal-eligible filter.
        self.assertEqual(data["jobs_found"], 2)
        self.assertEqual(data["jobs_added"], 2)
        self.assertEqual(
            Job.objects.filter(source_name="Himalayas").count(), 2
        )
        self.source.refresh_from_db()
        self.assertEqual(self.source.total_jobs_added, 2)
        self.assertIsNotNone(self.source.last_successful_sync)


class BookmarkTests(ApiTestData):
    def test_create_list_and_delete(self):
        response = self.client.post(
            "/api/bookmarks/",
            {"job_id": self.job_django.id, "notes": "Good fit"},
            format="json",
        )
        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.json()["job"]["title"], "Django Developer")
        self.assertEqual(response.json()["notes"], "Good fit")
        bookmark_id = response.json()["id"]

        response = self.client.get("/api/bookmarks/")
        self.assertEqual(response.json()["count"], 1)

        # One bookmark per job.
        response = self.client.post(
            "/api/bookmarks/", {"job_id": self.job_django.id}, format="json"
        )
        self.assertEqual(response.status_code, 400)

        response = self.client.delete(f"/api/bookmarks/{bookmark_id}/")
        self.assertEqual(response.status_code, 204)
        self.assertEqual(self.client.get("/api/bookmarks/").json()["count"], 0)

    def test_create_with_unknown_job_is_400(self):
        response = self.client.post(
            "/api/bookmarks/", {"job_id": 99999}, format="json"
        )
        self.assertEqual(response.status_code, 400)
        self.assertEqual(
            self.client.delete("/api/bookmarks/99999/").status_code, 404
        )


class ApplicationTests(ApiTestData):
    def test_create_patch_and_delete(self):
        response = self.client.post(
            "/api/applications/",
            {
                "job_id": self.job_intern.id,
                "application_status": "Applied",
                "applied_date": str(self.today),
                "notes": "Sent CV",
            },
            format="json",
        )
        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.json()["application_status"], "Applied")
        app_id = response.json()["id"]

        response = self.client.get("/api/applications/")
        self.assertEqual(response.json()["count"], 1)

        response = self.client.patch(
            f"/api/applications/{app_id}/",
            {"application_status": "Interview"},
            format="json",
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["application_status"], "Interview")

        response = self.client.delete(f"/api/applications/{app_id}/")
        self.assertEqual(response.status_code, 204)
        self.assertEqual(self.client.get("/api/applications/").json()["count"], 0)

    def test_create_defaults_to_interested_and_validates_status(self):
        response = self.client.post(
            "/api/applications/", {"job_id": self.job_intern.id}, format="json"
        )
        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.json()["application_status"], "Interested")
        response = self.client.post(
            "/api/applications/",
            {"job_id": self.job_intern.id, "application_status": "Hired"},
            format="json",
        )
        self.assertEqual(response.status_code, 400)


class DashboardTests(ApiTestData):
    def test_statistics_counts(self):
        SavedJob.objects.create(job=self.job_django, notes="later")
        Application.objects.create(
            job=self.job_intern, application_status="Applied"
        )
        Application.objects.create(
            job=self.job_react, application_status="Interested"
        )
        sync_time = timezone.now()
        Source.objects.filter(pk=self.source.pk).update(
            last_successful_sync=sync_time
        )
        response = self.client.get("/api/dashboard/statistics/")
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertEqual(data["total_jobs"], 8)
        self.assertEqual(data["jobs_added_today"], 8)
        self.assertEqual(data["active_jobs"], 6)
        self.assertEqual(data["internships"], 1)
        self.assertEqual(data["fresher_jobs"], 1)
        self.assertEqual(data["remote_jobs"], 4)
        self.assertEqual(data["saved_jobs"], 1)
        # Only "Applied" counts as submitted; "Interested" does not.
        self.assertEqual(data["applications_submitted"], 1)
        # DRF renders UTC datetimes with a "Z" suffix; parse it back.
        from datetime import datetime

        self.assertEqual(
            datetime.fromisoformat(data["last_sync"].replace("Z", "+00:00")),
            sync_time,
        )

    def test_statistics_with_no_data(self):
        Job.objects.all().delete()
        Source.objects.all().delete()
        response = self.client.get("/api/dashboard/statistics/")
        data = response.json()
        self.assertEqual(data["total_jobs"], 0)
        self.assertEqual(data["jobs_added_today"], 0)
        self.assertIsNone(data["last_sync"])


class MetaTests(ApiTestData):
    """GET /api/meta/ — the filter lists the frontend derives from
    the backend. Regression guard for the 2026-12-07 bug, when a
    hardcoded frontend copy of the Nepali list hid three sources."""

    def test_meta_returns_current_lists(self):
        response = self.client.get("/api/meta/")
        self.assertEqual(response.status_code, 200)
        data = response.json()
        # The 8 user-approved categories + the Other fallback, in
        # model order — the exact list the frontend dropdowns show.
        self.assertEqual(
            data["categories"],
            [
                "Software Development",
                "Web Development",
                "Mobile App Development",
                "AI & Data",
                "QA & Testing",
                "DevOps & Cloud",
                "Cybersecurity & Networking",
                "UI/UX & Graphic Design",
                "Other IT Roles",
            ],
        )
        self.assertEqual(data["categories"], [v for v, _ in JobCategory.choices])
        # The normalizer's parent cities plus Remote and Unknown.
        self.assertEqual(
            data["locations"],
            [
                "Kathmandu",
                "Lalitpur",
                "Bhaktapur",
                "Pokhara",
                "Butwal",
                "Biratnagar",
                "Chitwan",
                "Dharan",
                "Remote",
                "Unknown",
            ],
        )
        self.assertEqual(
            data["nepali_sources"],
            [
                "F3 Jobs",
                "InternSathi",
                "JobAxle",
                "JobsNepal",
                "Kumari Job",
                "Mero Rojgari",
                "Merojob",
                "SathiJob",
            ],
        )
        self.assertEqual(set(data["nepali_sources"]), set(NEPALI_SOURCE_NAMES))
        self.assertEqual(
            data["work_arrangements"],
            [v for v, _ in WorkArrangement.choices],
        )
        self.assertEqual(
            [t["value"] for t in data["job_types"]],
            ["full-time", "part-time", "internship", "contract", "not specified"],
        )
        self.assertEqual(
            data["application_statuses"],
            [v for v, _ in ApplicationStatus.choices],
        )
        self.assertEqual(
            data["log_statuses"], [v for v, _ in ScraperLogStatus.choices]
        )
        self.assertEqual(
            set(data["collectable_permissions"]),
            {"Authorized", "Public access permitted"},
        )

    def test_source_list_flags_nepali_sources(self):
        response = self.client.get("/api/sources/")
        self.assertEqual(response.status_code, 200)
        by_name = {s["source_name"]: s for s in response.json()["results"]}
        # Fixture rows: Merojob is Nepali, Himalayas is not.
        self.assertTrue(by_name["Merojob"]["is_nepali"])
        self.assertFalse(by_name["Himalayas"]["is_nepali"])
        self.assertFalse(by_name["Jobicy"]["is_nepali"])

    def test_nepali_sources_have_scrapers_except_f3(self):
        # Every Nepali source except F3 Jobs (no working scraper: its
        # job pages 404 to automated fetches) must have a registered
        # scraper, or the toggle would offer a source that never
        # collects. And every registered scraper name is a known
        # source — a typo'd registration shows up here, not live.
        registered = set(source_registry.registered_sources())
        for name in NEPALI_SOURCE_NAMES:
            if name == "F3 Jobs":
                self.assertNotIn(name, registered)
            else:
                self.assertIn(name, registered)
