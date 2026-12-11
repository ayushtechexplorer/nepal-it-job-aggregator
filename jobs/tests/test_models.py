"""Model tests for Phase 2 — creation, validation, constraints, expiry.

No real job website is hit anywhere here; all data is local fixtures.
"""

from datetime import timedelta

from django.core.exceptions import ValidationError
from django.db import IntegrityError
from django.test import TestCase
from django.utils import timezone

from jobs.models import (
    Application,
    Job,
    SavedJob,
    ScraperLog,
    Source,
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
        "location": "Kathmandu",
        "work_arrangement": "On-site",
        "source_name": "Himalayas",
        "source_job_id": "job-1",
        "original_job_url": "https://himalayas.app/jobs/job-1",
    }
    defaults.update(kwargs)
    return Job.objects.create(**defaults)


class JobModelTests(TestCase):
    def test_creation_defaults(self):
        job = make_job()
        self.assertTrue(job.is_active)
        self.assertFalse(job.is_expired)
        self.assertFalse(job.is_verified)
        self.assertEqual(job.job_type, "internship")
        self.assertEqual(job.required_skills, [])
        self.assertEqual(job.other_source_links, [])
        self.assertIsNotNone(job.collected_at)

    def test_normalized_title_auto_filled(self):
        job = make_job(title="  Python   Developer Intern ")
        self.assertEqual(job.normalized_title, "python developer intern")

    def test_explicit_normalized_title_is_kept(self):
        job = make_job(normalized_title="custom value")
        self.assertEqual(job.normalized_title, "custom value")

    def test_past_deadline_marks_expired_on_save(self):
        job = make_job(deadline=timezone.localdate() - timedelta(days=1))
        self.assertTrue(job.is_expired)

    def test_future_deadline_is_not_expired(self):
        job = make_job(deadline=timezone.localdate() + timedelta(days=30))
        self.assertFalse(job.is_expired)

    def test_no_deadline_is_not_expired(self):
        self.assertFalse(make_job().is_expired)

    def test_extending_deadline_unexpires(self):
        job = make_job(deadline=timezone.localdate() - timedelta(days=1))
        self.assertTrue(job.is_expired)
        job.deadline = timezone.localdate() + timedelta(days=10)
        job.save()
        self.assertFalse(job.is_expired)

    def test_refresh_expiry_status(self):
        job = make_job(deadline=timezone.localdate() + timedelta(days=5))
        self.assertFalse(job.refresh_expiry_status())
        job.deadline = timezone.localdate() - timedelta(days=1)
        job.save()
        # save() already set it; refresh reports no further change.
        self.assertFalse(job.refresh_expiry_status())
        self.assertTrue(job.is_expired)

    def test_duplicate_original_url_rejected(self):
        make_job()
        with self.assertRaises(IntegrityError):
            make_job(source_job_id="job-2")

    def test_duplicate_source_listing_rejected(self):
        make_job()
        with self.assertRaises(IntegrityError):
            make_job(original_job_url="https://himalayas.app/jobs/job-2")

    def test_same_source_job_id_different_source_is_fine(self):
        make_job()
        other = make_job(
            source_name="Remote OK",
            source_job_id="job-1",
            original_job_url="https://remoteok.com/jobs/job-1",
        )
        self.assertEqual(other.source_job_id, "job-1")

    def test_skills_json_round_trip(self):
        job = make_job(required_skills=["Python", "Django"])
        job.refresh_from_db()
        self.assertEqual(job.required_skills, ["Python", "Django"])

    def test_invalid_choice_fails_validation(self):
        job = make_job(job_category="Not a real category")
        with self.assertRaises(ValidationError):
            job.full_clean()

    def test_invalid_url_fails_validation(self):
        job = make_job(original_job_url="not-a-url")
        with self.assertRaises(ValidationError):
            job.full_clean()


class SourceModelTests(TestCase):
    def test_creation_defaults(self):
        source = Source.objects.create(
            source_name="F3 Jobs", base_url="https://www.f3jobs.com/"
        )
        self.assertEqual(source.permission_status, "Unknown")
        self.assertFalse(source.is_enabled)
        self.assertEqual(source.collection_interval, 60)
        self.assertEqual(source.total_jobs_found, 0)
        self.assertEqual(source.total_jobs_added, 0)

    def test_authorized_source_can_be_enabled(self):
        source = make_source()
        self.assertTrue(source.is_enabled)

    def test_public_source_can_be_enabled(self):
        source = make_source(
            name="F3 Jobs",
            base_url="https://www.f3jobs.com/",
            source_type="public_page",
            permission_status="Public access permitted",
        )
        self.assertTrue(source.is_enabled)

    def test_prohibited_source_cannot_be_enabled(self):
        with self.assertRaises(ValidationError):
            make_source(
                name="Merojob",
                base_url="https://merojob.com/",
                source_type="public_page",
                permission_status="Prohibited",
                is_enabled=True,
            )

    def test_permission_required_source_cannot_be_enabled(self):
        with self.assertRaises(ValidationError):
            make_source(
                name="JobsNepal",
                base_url="https://www.jobsnepal.com/",
                source_type="public_page",
                permission_status="Permission required",
                is_enabled=True,
            )

    def test_unknown_source_cannot_be_enabled(self):
        with self.assertRaises(ValidationError):
            make_source(
                name="Mystery Jobs",
                base_url="https://example.com/",
                permission_status="Unknown",
                is_enabled=True,
            )

    def test_prohibited_source_can_exist_disabled(self):
        source = make_source(
            name="Merojob",
            base_url="https://merojob.com/",
            source_type="public_page",
            permission_status="Prohibited",
            is_enabled=False,
        )
        self.assertFalse(source.is_enabled)

    def test_enabling_a_prohibited_source_later_is_blocked(self):
        source = make_source(
            name="Merojob",
            base_url="https://merojob.com/",
            source_type="public_page",
            permission_status="Prohibited",
            is_enabled=False,
        )
        source.is_enabled = True
        with self.assertRaises(ValidationError):
            source.save()

    def test_negative_interval_rejected(self):
        source = Source(
            source_name="Bad Interval",
            base_url="https://example.com/",
            collection_interval=-5,
        )
        with self.assertRaises(ValidationError):
            source.full_clean()


class SavedJobTests(TestCase):
    def test_one_bookmark_per_job(self):
        job = make_job()
        SavedJob.objects.create(job=job, notes="Apply this week")
        with self.assertRaises(IntegrityError):
            SavedJob.objects.create(job=job)

    def test_bookmark_goes_away_with_the_job(self):
        job = make_job()
        SavedJob.objects.create(job=job)
        job.delete()
        self.assertEqual(SavedJob.objects.count(), 0)


class ApplicationTests(TestCase):
    def test_default_status_is_interested(self):
        app = Application.objects.create(job=make_job())
        self.assertEqual(app.application_status, "Interested")

    def test_all_statuses_are_valid(self):
        job = make_job()
        for status in (
            "Interested",
            "Shortlisted",
            "Applied",
            "Interview",
            "Rejected",
            "Selected",
        ):
            Application.objects.create(job=job, application_status=status)
        self.assertEqual(Application.objects.count(), 6)

    def test_invalid_status_fails_validation(self):
        app = Application(job=make_job(), application_status="Hired")
        with self.assertRaises(ValidationError):
            app.full_clean()

    def test_application_survives_job_expiry(self):
        job = make_job(deadline=timezone.localdate() + timedelta(days=2))
        app = Application.objects.create(job=job, application_status="Applied")
        job.deadline = timezone.localdate() - timedelta(days=1)
        job.save()
        self.assertTrue(job.is_expired)
        app.refresh_from_db()
        self.assertEqual(app.application_status, "Applied")


class ScraperLogTests(TestCase):
    def test_creation_defaults(self):
        source = make_source()
        log = ScraperLog.objects.create(source=source, start_time=timezone.now())
        self.assertEqual(log.status, "skipped")
        self.assertEqual(log.jobs_found, 0)
        self.assertEqual(log.jobs_added, 0)
        self.assertEqual(log.duplicates_found, 0)
        self.assertEqual(log.errors, 0)
        self.assertIsNone(log.duration_seconds)

    def test_duration_seconds(self):
        source = make_source()
        start = timezone.now()
        log = ScraperLog.objects.create(
            source=source,
            start_time=start,
            finish_time=start + timedelta(seconds=90),
            status="success",
            jobs_found=12,
            jobs_added=10,
            duplicates_found=2,
        )
        self.assertEqual(log.duration_seconds, 90.0)

    def test_blocked_status_is_valid(self):
        source = make_source()
        log = ScraperLog.objects.create(
            source=source,
            start_time=timezone.now(),
            status="blocked",
            errors=1,
            error_message="403 from source",
        )
        self.assertEqual(log.status, "blocked")
