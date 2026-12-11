"""Django Admin for the Nepal IT Job Finder.

The Source guard lives in the model (Source.clean): a Prohibited
(or Permission-required / Unknown) source can never be enabled.
The admin enforces it automatically because ModelForm calls full_clean().
"""

from django.contrib import admin

from .models import Application, Job, SavedJob, ScraperLog, Source


@admin.register(Job)
class JobAdmin(admin.ModelAdmin):
    list_display = (
        "title",
        "company_name",
        "job_category",
        "experience_level",
        "location",
        "work_arrangement",
        "source_name",
        "posted_date",
        "deadline",
        "is_active",
        "is_expired",
        "is_verified",
    )
    list_filter = (
        "job_category",
        "job_type",
        "experience_level",
        "work_arrangement",
        "source_name",
        "is_active",
        "is_expired",
        "is_verified",
    )
    search_fields = ("title", "normalized_title", "company_name", "location")
    readonly_fields = ("collected_at", "created_at", "updated_at", "missed_checks")
    date_hierarchy = "posted_date"


@admin.register(Source)
class SourceAdmin(admin.ModelAdmin):
    list_display = (
        "source_name",
        "source_type",
        "permission_status",
        "is_enabled",
        "collection_interval",
        "last_successful_sync",
        "total_jobs_found",
        "total_jobs_added",
        "last_error",
    )
    list_filter = ("permission_status", "source_type", "is_enabled")
    search_fields = ("source_name", "base_url")
    readonly_fields = (
        "last_checked_at",
        "last_successful_sync",
        "next_scheduled_sync",
        "is_syncing",
        "sync_started_at",
        "total_jobs_found",
        "total_jobs_added",
    )
    fieldsets = (
        (None, {"fields": ("source_name", "base_url", "source_type", "collection_method")}),
        (
            "Permission",
            {
                "fields": ("permission_status", "is_enabled"),
                "description": (
                    "Only 'Authorized' and 'Public access permitted' sources "
                    "may be enabled. A Prohibited source can never be enabled."
                ),
            },
        ),
        (
            "Sync",
            {
                "fields": (
                    "collection_interval",
                    "last_checked_at",
                    "last_successful_sync",
                    "next_scheduled_sync",
                    "is_syncing",
                    "sync_started_at",
                    "last_error",
                    "total_jobs_found",
                    "total_jobs_added",
                )
            },
        ),
    )


@admin.register(SavedJob)
class SavedJobAdmin(admin.ModelAdmin):
    list_display = ("job", "saved_at")
    search_fields = ("job__title", "job__company_name", "notes")
    readonly_fields = ("saved_at",)


@admin.register(Application)
class ApplicationAdmin(admin.ModelAdmin):
    list_display = (
        "job",
        "application_status",
        "applied_date",
        "interview_date",
    )
    list_filter = ("application_status",)
    search_fields = ("job__title", "job__company_name", "notes")


@admin.register(ScraperLog)
class ScraperLogAdmin(admin.ModelAdmin):
    list_display = (
        "source",
        "status",
        "start_time",
        "finish_time",
        "jobs_found",
        "jobs_added",
        "duplicates_found",
        "errors",
    )
    list_filter = ("status", "source")
    search_fields = ("source__source_name", "error_message")
    readonly_fields = ("start_time", "finish_time")
