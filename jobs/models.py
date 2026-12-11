"""Data models for the Nepal IT Job Finder.

Field lists are fixed by the master prompt / docs/architecture.md.
Never invent salary, deadlines, experience, or company details —
nullable where the source does not provide them.
"""

from django.core.exceptions import ValidationError
from django.db import models
from django.utils import timezone


class JobCategory(models.TextChoices):
    # The user's 8 categories (approved 2026-12-07, replacing the
    # earlier 12); Other IT Roles is the fallback bucket only
    # (see scrapers/normalizer.py).
    SOFTWARE_DEVELOPMENT = "Software Development", "Software Development"
    WEB_DEVELOPMENT = "Web Development", "Web Development"
    MOBILE_APP_DEVELOPMENT = "Mobile App Development", "Mobile App Development"
    AI_AND_DATA = "AI & Data", "AI & Data"
    QA_AND_TESTING = "QA & Testing", "QA & Testing"
    DEVOPS_AND_CLOUD = "DevOps & Cloud", "DevOps & Cloud"
    CYBERSECURITY_AND_NETWORKING = (
        "Cybersecurity & Networking",
        "Cybersecurity & Networking",
    )
    UI_UX_AND_GRAPHIC_DESIGN = (
        "UI/UX & Graphic Design",
        "UI/UX & Graphic Design",
    )
    OTHER_IT_ROLES = "Other IT Roles", "Other IT Roles"


class ClassificationConfidence(models.TextChoices):
    """How sure the classifier is about a job's category.

    high: clear title + matching responsibilities/tech.
    medium: generic title but relevant tech/responsibilities, or a
    clear title with no corroborating text.
    low: insufficient or conflicting info (usually Other IT Roles).
    """

    HIGH = "high", "High"
    MEDIUM = "medium", "Medium"
    LOW = "low", "Low"


class JobType(models.TextChoices):
    FULL_TIME = "full-time", "Full-time"
    PART_TIME = "part-time", "Part-time"
    INTERNSHIP = "internship", "Internship"
    CONTRACT = "contract", "Contract"
    NOT_SPECIFIED = "not specified", "Not specified"


class ExperienceLevel(models.TextChoices):
    INTERNSHIP = "Internship", "Internship"
    FRESHER = "Fresher", "Fresher"
    ENTRY_LEVEL = "Entry-level", "Entry-level"
    JUNIOR = "Junior", "Junior"
    MID_LEVEL = "Mid-level", "Mid-level"
    SENIOR = "Senior", "Senior"
    EXPERIENCED = "Experienced", "Experienced"
    NOT_SPECIFIED = "Not specified", "Not specified"


class WorkArrangement(models.TextChoices):
    ON_SITE = "On-site", "On-site"
    HYBRID = "Hybrid", "Hybrid"
    REMOTE = "Remote", "Remote"
    # Nothing in the listing determines the arrangement: never guess.
    UNKNOWN = "Unknown", "Unknown"


class SourceType(models.TextChoices):
    OFFICIAL_API = "official_api", "Official API"
    RSS_FEED = "rss_feed", "RSS/Atom feed"
    PUBLIC_PAGE = "public_page", "Public page"
    MANUAL = "manual", "Manual entry"


class PermissionStatus(models.TextChoices):
    AUTHORIZED = "Authorized", "Authorized"
    PUBLIC = "Public access permitted", "Public access permitted"
    PERMISSION_REQUIRED = "Permission required", "Permission required"
    PROHIBITED = "Prohibited", "Prohibited"
    UNKNOWN = "Unknown", "Unknown"


class ApplicationStatus(models.TextChoices):
    INTERESTED = "Interested", "Interested"
    SHORTLISTED = "Shortlisted", "Shortlisted"
    APPLIED = "Applied", "Applied"
    INTERVIEW = "Interview", "Interview"
    REJECTED = "Rejected", "Rejected"
    SELECTED = "Selected", "Selected"


class ScraperLogStatus(models.TextChoices):
    SUCCESS = "success", "Success"
    PARTIAL = "partial", "Partial"
    FAILED = "failed", "Failed"
    BLOCKED = "blocked", "Blocked"
    SKIPPED = "skipped", "Skipped"


# Only these permission statuses may ever be enabled for collection.
COLLECTABLE_PERMISSIONS = frozenset(
    {PermissionStatus.AUTHORIZED, PermissionStatus.PUBLIC}
)


# The Nepali-portal sources. SINGLE SOURCE OF TRUTH for the
# "Nepali companies only" toggle: the API exposes it (SourceSerializer
# ``is_nepali`` and ``GET /api/meta/``) and the frontend derives the
# toggle from the API — it must NEVER be hardcoded in the frontend
# again. Lesson 2026-12-07: a hardcoded copy in FilterBar.jsx listed
# only the original 5 Nepali sources, so JobAxle / Mero Rojgari /
# SathiJob jobs were hidden while the toggle was on. When a Nepali
# source is added or removed, update this set (and
# docs/adding-a-source.md) — nothing else needs the list.
# F3 Jobs has no working scraper (its job pages 404 to automated
# fetches), so it stays listed but collects nothing.
NEPALI_SOURCE_NAMES = frozenset(
    {
        "JobsNepal",
        "InternSathi",
        "F3 Jobs",
        "Merojob",
        "Kumari Job",
        "JobAxle",
        "Mero Rojgari",
        "SathiJob",
    }
)


class Job(models.Model):
    """One job listing, collected from a permitted source."""

    title = models.CharField(max_length=300)
    company_name = models.CharField(max_length=200)
    normalized_title = models.CharField(max_length=300, blank=True, db_index=True)
    job_category = models.CharField(
        max_length=50,
        choices=JobCategory.choices,
        default=JobCategory.OTHER_IT_ROLES,
    )
    classification_confidence = models.CharField(
        max_length=10,
        choices=ClassificationConfidence.choices,
        default=ClassificationConfidence.LOW,
        help_text="How sure the classifier is about job_category.",
    )
    job_type = models.CharField(
        max_length=20, choices=JobType.choices, default=JobType.NOT_SPECIFIED
    )
    experience_level = models.CharField(
        max_length=20,
        choices=ExperienceLevel.choices,
        default=ExperienceLevel.NOT_SPECIFIED,
    )
    location = models.CharField(max_length=200, blank=True, db_index=True)
    # The location text as the source stated it (e.g. "Pulchowk,
    # Lalitpur"). ``location`` holds the parent city used by the
    # filter; this field is what the job details page shows.
    original_location = models.CharField(max_length=200, blank=True, default="")
    work_arrangement = models.CharField(
        max_length=20,
        choices=WorkArrangement.choices,
        default=WorkArrangement.UNKNOWN,
    )
    description = models.TextField(blank=True, default="")
    requirements = models.TextField(blank=True, default="")
    required_skills = models.JSONField(default=list, blank=True)
    salary_min = models.DecimalField(
        max_digits=12, decimal_places=2, null=True, blank=True
    )
    salary_max = models.DecimalField(
        max_digits=12, decimal_places=2, null=True, blank=True
    )
    salary_currency = models.CharField(max_length=3, blank=True, default="")
    application_url = models.URLField(max_length=1000, null=True, blank=True)
    original_job_url = models.URLField(
        max_length=1000, unique=True, null=True, blank=True
    )
    source_name = models.CharField(max_length=100)
    source_job_id = models.CharField(max_length=200, null=True, blank=True)
    posted_date = models.DateField(null=True, blank=True)
    deadline = models.DateField(null=True, blank=True)
    collected_at = models.DateTimeField(auto_now_add=True)
    last_seen_at = models.DateTimeField(default=timezone.now)
    is_active = models.BooleanField(default=True, db_index=True)
    is_expired = models.BooleanField(default=False)
    is_verified = models.BooleanField(default=False)
    # Cross-source duplicates: links to the same vacancy on other platforms.
    # (Architecture §4, decided in Phase 2: a JSON list on the Job.)
    other_source_links = models.JSONField(default=list, blank=True)
    # Phase 6: consecutive successful checks that did not see this
    # listing. At JOB_MISSING_CHECKS_BEFORE_INACTIVE it counts as
    # unavailable and is_active becomes False.
    missed_checks = models.PositiveIntegerField(
        default=0,
        help_text="Consecutive successful checks that did not see this listing.",
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-collected_at", "-id"]
        constraints = [
            models.UniqueConstraint(
                fields=["source_name", "source_job_id"],
                name="unique_source_listing",
            ),
        ]
        indexes = [
            models.Index(fields=["company_name"]),
            models.Index(fields=["posted_date"]),
            models.Index(fields=["deadline"]),
            models.Index(fields=["is_active"]),
        ]

    def __str__(self):
        return f"{self.title} — {self.company_name}"

    @staticmethod
    def basic_normalize_title(title: str) -> str:
        """Phase 2 stopgap: strip, collapse whitespace, lowercase.

        The Phase 3 normalizer takes over variant unification
        (e.g. "Python Dev" -> "Python Developer").
        """
        return " ".join((title or "").split()).lower()

    @property
    def is_deadline_passed(self) -> bool:
        """True when a confirmed deadline has passed (never for no deadline)."""
        if self.deadline is None:
            return False
        return self.deadline < timezone.localdate()

    def refresh_expiry_status(self) -> bool:
        """Recompute is_expired from the deadline; save if it changed.

        Returns True when the flag changed. Used by the scheduler (Phase 6).
        """
        new_value = self.is_deadline_passed
        if self.is_expired != new_value:
            self.is_expired = new_value
            self.save(update_fields=["is_expired", "updated_at"])
            return True
        return False

    def save(self, *args, **kwargs):
        if not self.normalized_title:
            self.normalized_title = self.basic_normalize_title(self.title)
        if self.deadline is not None:
            # A confirmed deadline that has passed means expired;
            # extending the deadline un-expires the listing.
            self.is_expired = self.is_deadline_passed
        super().save(*args, **kwargs)


class Source(models.Model):
    """A job source and its collection permission / sync state."""

    source_name = models.CharField(max_length=100, unique=True)
    base_url = models.URLField(max_length=500)
    source_type = models.CharField(
        max_length=20, choices=SourceType.choices, default=SourceType.PUBLIC_PAGE
    )
    collection_method = models.CharField(max_length=300, blank=True, default="")
    permission_status = models.CharField(
        max_length=30,
        choices=PermissionStatus.choices,
        default=PermissionStatus.UNKNOWN,
    )
    is_enabled = models.BooleanField(default=False)
    collection_interval = models.PositiveIntegerField(
        default=60, help_text="Minutes between syncs."
    )
    last_checked_at = models.DateTimeField(null=True, blank=True)
    last_successful_sync = models.DateTimeField(null=True, blank=True)
    last_error = models.TextField(blank=True, default="")
    total_jobs_found = models.PositiveIntegerField(default=0)
    total_jobs_added = models.PositiveIntegerField(default=0)
    # Phase 6: per-source sync lock (architecture §6 — a Source.is_syncing
    # flag). Set atomically while a collection runs (scheduler process or
    # manual API sync) so the same source never collects twice at once.
    # A stale flag (crashed run) is reclaimed by age; see scheduler.locks.
    is_syncing = models.BooleanField(default=False)
    sync_started_at = models.DateTimeField(null=True, blank=True)
    # Phase 6: next scheduled run, recorded by the scheduler so the
    # dashboard can show it (updated after every run and at startup).
    next_scheduled_sync = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["source_name"]

    def __str__(self):
        return self.source_name

    def clean(self):
        super().clean()
        if self.is_enabled and self.permission_status not in COLLECTABLE_PERMISSIONS:
            raise ValidationError(
                {
                    "is_enabled": (
                        "This source cannot be enabled for automated collection: "
                        f"permission status is {self.permission_status!r}. "
                        "Only 'Authorized' and 'Public access permitted' "
                        "sources may be enabled."
                    )
                }
            )

    def save(self, *args, **kwargs):
        # Model-layer enforcement: a Prohibited (or Permission-required /
        # Unknown) source can never be enabled — not even from the shell.
        self.full_clean()
        super().save(*args, **kwargs)


class SavedJob(models.Model):
    """A bookmarked job (single-user app, no user model in v1)."""

    job = models.ForeignKey(Job, on_delete=models.CASCADE, related_name="bookmarks")
    saved_at = models.DateTimeField(auto_now_add=True)
    notes = models.TextField(blank=True, default="")

    class Meta:
        ordering = ["-saved_at"]
        constraints = [
            models.UniqueConstraint(fields=["job"], name="unique_bookmark_per_job"),
        ]

    def __str__(self):
        return f"Saved: {self.job}"


class Application(models.Model):
    """Application tracker row. Kept even when the job expires."""

    job = models.ForeignKey(
        Job, on_delete=models.CASCADE, related_name="applications"
    )
    application_status = models.CharField(
        max_length=20,
        choices=ApplicationStatus.choices,
        default=ApplicationStatus.INTERESTED,
    )
    applied_date = models.DateField(null=True, blank=True)
    notes = models.TextField(blank=True, default="")
    interview_date = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-id"]

    def __str__(self):
        return f"{self.job} — {self.application_status}"


class ScraperLog(models.Model):
    """One row per collection attempt, per source."""

    source = models.ForeignKey(
        Source, on_delete=models.CASCADE, related_name="scraper_logs"
    )
    start_time = models.DateTimeField()
    finish_time = models.DateTimeField(null=True, blank=True)
    status = models.CharField(
        max_length=20,
        choices=ScraperLogStatus.choices,
        default=ScraperLogStatus.SKIPPED,
    )
    jobs_found = models.PositiveIntegerField(default=0)
    jobs_added = models.PositiveIntegerField(default=0)
    duplicates_found = models.PositiveIntegerField(default=0)
    errors = models.PositiveIntegerField(default=0)
    error_message = models.TextField(blank=True, default="")

    class Meta:
        ordering = ["-start_time"]

    def __str__(self):
        return f"{self.source} — {self.status} ({self.start_time})"

    @property
    def duration_seconds(self):
        """Run duration in seconds, or None while the run is unfinished."""
        if self.finish_time is None:
            return None
        return (self.finish_time - self.start_time).total_seconds()
