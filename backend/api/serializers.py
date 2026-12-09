"""DRF serializers for the Nepal IT Job Finder API (Phase 4).

Jobs are read-only through the API — listings only ever enter the
database through a scraper (or the Django admin for manual entry), never
through a POST. Bookmarks and applications are the writable resources.
"""

from rest_framework import serializers

from jobs.models import (
    NEPALI_SOURCE_NAMES,
    Application,
    Job,
    SavedJob,
    ScraperLog,
    Source,
)


def _attribution_for(source_name: str):
    """Licence attribution for a source, or None.

    Authorized sources require visible link-back credit (architecture
    §12). The Job API carries it so the frontend can display it on the
    Job Details page.
    """
    # Local import: the scraper package pulls in jobs.models, so keep the
    # import here and out of module scope.
    from scrapers.source_registry import get_scraper_class

    cls = get_scraper_class(source_name)
    if cls is None or not getattr(cls, "attribution", ""):
        return None
    return {
        "text": cls.attribution,
        "url": getattr(cls, "attribution_url", "") or None,
    }


class JobSerializer(serializers.ModelSerializer):
    attribution = serializers.SerializerMethodField()

    class Meta:
        model = Job
        fields = [
            "id",
            "title",
            "company_name",
            "normalized_title",
            "job_category",
            "classification_confidence",
            "job_type",
            "experience_level",
            "location",
            "original_location",
            "work_arrangement",
            "description",
            "requirements",
            "required_skills",
            "salary_min",
            "salary_max",
            "salary_currency",
            "application_url",
            "original_job_url",
            "source_name",
            "source_job_id",
            "posted_date",
            "deadline",
            "collected_at",
            "last_seen_at",
            "is_active",
            "is_expired",
            "is_verified",
            "other_source_links",
            "created_at",
            "updated_at",
            "attribution",
        ]
        read_only_fields = fields

    def get_attribution(self, obj):
        return _attribution_for(obj.source_name)


class SourceSerializer(serializers.ModelSerializer):
    # Derived from jobs.models.NEPALI_SOURCE_NAMES — the frontend's
    # "Nepali companies only" toggle filters on this flag, so a new
    # Nepali source shows up there with no frontend change.
    is_nepali = serializers.SerializerMethodField()

    class Meta:
        model = Source
        fields = [
            "id",
            "source_name",
            "base_url",
            "source_type",
            "collection_method",
            "permission_status",
            "is_enabled",
            "is_nepali",
            "collection_interval",
            "last_checked_at",
            "last_successful_sync",
            "next_scheduled_sync",
            "is_syncing",
            "last_error",
            "total_jobs_found",
            "total_jobs_added",
        ]
        read_only_fields = fields

    def get_is_nepali(self, obj):
        return obj.source_name in NEPALI_SOURCE_NAMES


class ScraperLogSerializer(serializers.ModelSerializer):
    duration_seconds = serializers.ReadOnlyField()

    class Meta:
        model = ScraperLog
        fields = [
            "id",
            "source",
            "start_time",
            "finish_time",
            "duration_seconds",
            "status",
            "jobs_found",
            "jobs_added",
            "duplicates_found",
            "errors",
            "error_message",
        ]
        read_only_fields = fields


class SavedJobSerializer(serializers.ModelSerializer):
    """A bookmark: nested job for reading, job_id for creating."""

    job = JobSerializer(read_only=True)
    job_id = serializers.PrimaryKeyRelatedField(
        queryset=Job.objects.all(), source="job", write_only=True
    )

    class Meta:
        model = SavedJob
        fields = ["id", "job", "job_id", "saved_at", "notes"]
        read_only_fields = ["id", "saved_at"]

    def validate(self, attrs):
        job = attrs.get("job")
        if job is not None and SavedJob.objects.filter(job=job).exists():
            raise serializers.ValidationError(
                {"job_id": "This job is already bookmarked."}
            )
        return attrs


class ApplicationSerializer(serializers.ModelSerializer):
    """An application-tracker row: nested job for reading, job_id for writes."""

    job = JobSerializer(read_only=True)
    job_id = serializers.PrimaryKeyRelatedField(
        queryset=Job.objects.all(), source="job", write_only=True
    )

    class Meta:
        model = Application
        fields = [
            "id",
            "job",
            "job_id",
            "application_status",
            "applied_date",
            "notes",
            "interview_date",
        ]
        read_only_fields = ["id"]
