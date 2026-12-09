"""DRF views for the Nepal IT Job Finder API (Phase 4).

Local personal app: no authentication in v1. Destructive actions are
limited by design — there is no endpoint that deletes jobs or sources,
in bulk or otherwise, and the sync endpoint refuses Prohibited /
disabled / unregistered sources before any collection runs.
"""

import threading
from datetime import date, timedelta

from django.core.exceptions import ValidationError as DjangoValidationError
from django.db.models import F, Max, Q
from django.utils import timezone
from rest_framework import status, viewsets
from rest_framework.decorators import action, api_view
from rest_framework.exceptions import ValidationError
from rest_framework.response import Response

from jobs.models import (
    COLLECTABLE_PERMISSIONS,
    NEPALI_SOURCE_NAMES,
    Application,
    ApplicationStatus,
    ExperienceLevel,
    Job,
    JobCategory,
    JobType,
    SavedJob,
    ScraperLog,
    ScraperLogStatus,
    Source,
    WorkArrangement,
)
from scrapers import source_registry
from scrapers.normalizer import NEPAL_CITIES
from scrapers.base_scraper import (
    SourceDisabled,
    SourceNotCollectable,
    SourceNotRegistered,
)
from scheduler import locks as scheduler_locks
from scheduler.locks import SyncAlreadyRunning
from .pagination import StandardPagination
from .serializers import (
    ApplicationSerializer,
    JobSerializer,
    SavedJobSerializer,
    ScraperLogSerializer,
    SourceSerializer,
)


# --- query-param helpers -----------------------------------------------------


def _parse_bool_param(request, name, default=False):
    """?include_expired=true — anything else unrecognised is a 400."""
    raw = request.query_params.get(name)
    if raw is None:
        return default
    low = raw.strip().lower()
    if low in ("1", "true", "yes"):
        return True
    if low in ("0", "false", "no"):
        return False
    raise ValidationError(
        {"detail": f"Invalid {name} value {raw!r}: use true or false."}
    )


def _parse_date_param(request, name):
    """?posted_after=2026-12-01 — YYYY-MM-DD, 400 on anything else."""
    raw = request.query_params.get(name)
    if raw is None:
        return None
    try:
        return date.fromisoformat(raw.strip())
    except ValueError:
        raise ValidationError(
            {"detail": f"Invalid date for {name}: {raw!r}. Use YYYY-MM-DD."}
        )


def _choice_param(request, name, choices_enum):
    """Exact-match choice filter; an unknown value is a 400, not an empty page."""
    raw = request.query_params.get(name)
    if raw is None:
        return None
    valid = {choice.value for choice in choices_enum}
    if raw not in valid:
        raise ValidationError(
            {
                "detail": f"Invalid {name} value {raw!r}. "
                f"Valid values: {sorted(valid)}."
            }
        )
    return raw


# Role words are near-synonyms in tech hiring: a "Python Engineer" is a
# relevant result for a "Python Developer" search, and vice versa. They
# match as a family for *inclusion*; ranking still uses the literal words.
_ROLE_SYNONYMS = {
    "developer": {"developer", "engineer", "programmer"},
    "engineer": {"developer", "engineer", "programmer"},
    "programmer": {"developer", "engineer", "programmer"},
}


def _word_variants(word):
    """The words a query word may match as (itself, or its role family)."""
    return _ROLE_SYNONYMS.get(word, {word})


# --- jobs --------------------------------------------------------------------


class JobViewSet(viewsets.ReadOnlyModelViewSet):
    """List / detail plus the search and shortcut list actions (§7)."""

    serializer_class = JobSerializer
    pagination_class = StandardPagination

    def get_queryset(self):
        qs = self._visible_jobs(self.request)
        qs = self._apply_filters(self.request, qs)
        return self._apply_sorting(self.request, qs)

    @staticmethod
    def _visible_jobs(request):
        # Expired / inactive listings are hidden by default (architecture
        # §8); the frontend asks for them explicitly when it wants them.
        qs = Job.objects.all()
        if not _parse_bool_param(request, "include_expired", False):
            qs = qs.filter(is_expired=False)
        if not _parse_bool_param(request, "include_inactive", False):
            qs = qs.filter(is_active=True)
        return qs

    def _apply_filters(self, request, qs):
        category = _choice_param(request, "category", JobCategory)
        if category:
            qs = qs.filter(job_category=category)
        job_type = _choice_param(request, "job_type", JobType)
        if job_type:
            qs = qs.filter(job_type=job_type)
        experience = _choice_param(request, "experience_level", ExperienceLevel)
        if experience:
            qs = qs.filter(experience_level=experience)
        arrangement = _choice_param(request, "work_arrangement", WorkArrangement)
        if arrangement:
            qs = qs.filter(work_arrangement=arrangement)
        location = request.query_params.get("location")
        if location:
            qs = qs.filter(location__icontains=location.strip())
        source = request.query_params.get("source")
        if source:
            qs = qs.filter(source_name__iexact=source.strip())
        posted_after = _parse_date_param(request, "posted_after")
        if posted_after:
            qs = qs.filter(posted_date__gte=posted_after)
        posted_before = _parse_date_param(request, "posted_before")
        if posted_before:
            qs = qs.filter(posted_date__lte=posted_before)
        deadline_after = _parse_date_param(request, "deadline_after")
        if deadline_after:
            qs = qs.filter(deadline__gte=deadline_after)
        deadline_before = _parse_date_param(request, "deadline_before")
        if deadline_before:
            qs = qs.filter(deadline__lte=deadline_before)
        return qs

    @staticmethod
    def _apply_sorting(request, qs):
        sort = (request.query_params.get("sort") or "newest").strip().lower()
        newest = [F("posted_date").desc(nulls_last=True), "-collected_at", "-id"]
        if sort == "newest":
            return qs.order_by(*newest)
        if sort == "oldest":
            return qs.order_by(
                F("posted_date").asc(nulls_last=True), "collected_at", "id"
            )
        if sort == "deadline":
            return qs.order_by(F("deadline").asc(nulls_last=True), *newest)
        if sort == "relevant":
            # No query on the list endpoint: most relevant = newest first.
            return qs.order_by(*newest)
        raise ValidationError(
            {
                "detail": f"Invalid sort value {sort!r}. "
                "Use newest, oldest, deadline or relevant."
            }
        )

    def _paginated_list(self, qs):
        page = self.paginate_queryset(qs)
        if page is not None:
            return self.get_paginated_response(
                self.get_serializer(page, many=True).data
            )
        return Response(self.get_serializer(qs, many=True).data)

    @action(detail=False, methods=["get"])
    def search(self, request):
        """Weighted search: ?q=Python+Developer.

        Every word of the query must appear somewhere (title, skills,
        description, requirements or company) — that is what keeps
        unrelated roles out. Role words match as a family for inclusion
        (developer ~ engineer ~ programmer), so a "Python Engineer" is a
        relevant result for a "Python Developer" search. Results are
        ranked: exact title match, then phrase in the title, then title
        words, skills, description, company. The same list filters
        (category, experience, …) apply.
        """
        q = (request.query_params.get("q") or "").strip()
        if not q:
            raise ValidationError(
                {
                    "detail": "Provide a search term, "
                    "e.g. /api/jobs/search/?q=Python+Developer"
                }
            )
        words = [w.lower() for w in q.split() if len(w) >= 2]
        if not words:
            raise ValidationError(
                {"detail": "Provide a search term of at least 2 characters."}
            )
        phrase = q.lower()
        qs = self._apply_filters(request, self._visible_jobs(request))
        for word in words:
            word_match = Q()
            for variant in _word_variants(word):
                word_match |= (
                    Q(title__icontains=variant)
                    | Q(normalized_title__icontains=variant)
                    | Q(company_name__icontains=variant)
                    | Q(description__icontains=variant)
                    | Q(requirements__icontains=variant)
                    # NOTE: __icontains on the JSON skills list works on
                    # SQLite (verified); PostgreSQL does not support it —
                    # revisit if/when the database moves (a Skill model or
                    # a search vector would replace it).
                    | Q(required_skills__icontains=variant)
                )
            qs = qs.filter(word_match)
        # Score in Python: the weights are easier to read and test here
        # than as nested Case/When annotations, and the data set is local.
        scored = [
            (_search_score(job, words, phrase), job) for job in qs[:500]
        ]
        scored.sort(key=lambda item: (-item[0], _posted_sort_key(item[1])))
        ordered = [job for _, job in scored]
        page = self.paginate_queryset(ordered)
        if page is not None:
            return self.get_paginated_response(
                self.get_serializer(page, many=True).data
            )
        return Response(self.get_serializer(ordered, many=True).data)

    @action(detail=False, methods=["get"])
    def recent(self, request):
        """Jobs collected in the last 7 days, newest first."""
        since = timezone.now() - timedelta(days=7)
        qs = self._visible_jobs(request).filter(collected_at__gte=since)
        return self._paginated_list(qs.order_by("-collected_at", "-id"))

    @action(detail=False, methods=["get"])
    def internships(self, request):
        qs = self._visible_jobs(request).filter(
            Q(job_type=JobType.INTERNSHIP.value)
            | Q(experience_level=ExperienceLevel.INTERNSHIP.value)
        )
        return self._paginated_list(self._newest_first(qs))

    @action(detail=False, methods=["get"])
    def remote(self, request):
        qs = self._visible_jobs(request).filter(
            work_arrangement=WorkArrangement.REMOTE.value
        )
        return self._paginated_list(self._newest_first(qs))

    @action(detail=False, methods=["get"])
    def fresher(self, request):
        qs = self._visible_jobs(request).filter(
            experience_level__in=[
                ExperienceLevel.FRESHER.value,
                ExperienceLevel.ENTRY_LEVEL.value,
            ]
        )
        return self._paginated_list(self._newest_first(qs))

    @action(detail=False, methods=["get"])
    def expiring(self, request):
        """Deadlines in the next 14 days, soonest first."""
        today = timezone.localdate()
        qs = self._visible_jobs(request).filter(
            deadline__isnull=False,
            deadline__gte=today,
            deadline__lte=today + timedelta(days=14),
        )
        return self._paginated_list(
            qs.order_by(F("deadline").asc(nulls_last=True), "-collected_at", "-id")
        )

    @staticmethod
    def _newest_first(qs):
        return qs.order_by(
            F("posted_date").desc(nulls_last=True), "-collected_at", "-id"
        )


def _search_score(job, words, phrase):
    """Relevance points for one job: exact title > phrase in title >
    title words > skills > description/requirements > company."""
    score = 0
    title = job.normalized_title or ""
    if title == phrase:
        score += 100
    elif phrase in title:
        score += 50
    skills = " ".join(str(s).lower() for s in (job.required_skills or []))
    text = f"{job.description or ''} {job.requirements or ''}".lower()
    company = (job.company_name or "").lower()
    for word in words:
        if word in title:
            score += 30
        if word in skills:
            score += 20
        if word in text:
            score += 10
        if word in company:
            score += 5
    # Every query word in the title or skills (not just the description)
    # means a closer match than a description-only hit.
    if all(word in title or word in skills for word in words):
        score += 20
    return score


def _posted_sort_key(job):
    """Sort helper: dated jobs before undated ones, newest first."""
    posted = job.posted_date
    # date.min sorts first when negated via reverse — instead return a
    # tuple the caller negates: (has no date, -ordinal).
    if posted is None:
        return (1, 0)
    return (0, -posted.toordinal())


# --- sources -----------------------------------------------------------------


def trigger_sync(source: Source):
    """Run one collection for a source in a worker thread.

    Returns the ScraperLog row for the run, or None if the run is still
    going after the wait (the caller answers 202 then). The collector
    itself writes the log row.

    Raises SyncAlreadyRunning when the scheduler (or another manual
    sync) is already collecting this source — the per-source lock is
    shared between this process and the scheduler process.
    """
    scraper = source_registry.get_scraper(source)
    if not scheduler_locks.acquire_sync_lock(source):
        raise SyncAlreadyRunning(
            f"A sync is already running for {source.source_name}."
        )
    outcome = {}

    def _run():
        try:
            scraper.collect()
        except Exception as exc:  # collect() normally logs its own failures
            outcome["error"] = str(exc)
        finally:
            scheduler_locks.release_sync_lock(source)

    thread = threading.Thread(
        target=_run, daemon=True, name=f"sync-{source.source_name}"
    )
    thread.start()
    thread.join(timeout=180)
    if thread.is_alive():
        return None
    if "error" in outcome:
        raise RuntimeError(outcome["error"])
    return (
        ScraperLog.objects.filter(source=source)
        .order_by("-start_time", "-id")
        .first()
    )


class SourceViewSet(viewsets.ReadOnlyModelViewSet):
    queryset = Source.objects.all()
    serializer_class = SourceSerializer
    pagination_class = StandardPagination

    @action(detail=False, methods=["get"])
    def logs(self, request):
        """All scraper logs, newest first; ?source=<id or name> filters."""
        qs = ScraperLog.objects.select_related("source").all()
        source_param = request.query_params.get("source")
        if source_param:
            source_param = source_param.strip()
            if source_param.isdigit():
                qs = qs.filter(source_id=int(source_param))
            else:
                qs = qs.filter(source__source_name__iexact=source_param)
        qs = qs.order_by("-start_time", "-id")
        page = self.paginate_queryset(qs)
        if page is not None:
            return self.get_paginated_response(
                ScraperLogSerializer(page, many=True).data
            )
        return Response(ScraperLogSerializer(qs, many=True).data)

    @action(detail=True, methods=["post"])
    def sync(self, request, pk=None):
        """Manual sync: runs the source's collector, returns its log row.

        Refuses before any collection when the source may not be
        collected (Prohibited / Permission-required / Unknown, disabled,
        or no scraper registered).
        """
        source = self.get_object()
        if source.permission_status not in COLLECTABLE_PERMISSIONS:
            return Response(
                {
                    "detail": (
                        f"{source.source_name} has permission status "
                        f"{source.permission_status!r}; automated "
                        "collection is not permitted."
                    )
                },
                status=status.HTTP_400_BAD_REQUEST,
            )
        if not source.is_enabled:
            return Response(
                {
                    "detail": (
                        f"{source.source_name} is disabled; enable it in "
                        "the admin before syncing."
                    )
                },
                status=status.HTTP_400_BAD_REQUEST,
            )
        if source_registry.get_scraper_class(source.source_name) is None:
            return Response(
                {
                    "detail": (
                        f"No scraper is registered for "
                        f"{source.source_name!r}."
                    )
                },
                status=status.HTTP_400_BAD_REQUEST,
            )
        try:
            log = trigger_sync(source)
        except (SourceNotCollectable, SourceDisabled, SourceNotRegistered) as exc:
            return Response(
                {"detail": str(exc)}, status=status.HTTP_400_BAD_REQUEST
            )
        except SyncAlreadyRunning as exc:
            # A scheduled run (or another manual sync) holds this
            # source's lock — no overlap, just report it as in progress.
            return Response(
                {
                    "detail": (
                        f"{exc} Check /api/sources/logs/ for the result."
                    )
                },
                status=status.HTTP_202_ACCEPTED,
            )
        if log is None:
            return Response(
                {
                    "detail": (
                        "Sync is still running for this source; check "
                        "/api/sources/logs/ for the result."
                    )
                },
                status=status.HTTP_202_ACCEPTED,
            )
        return Response(ScraperLogSerializer(log).data)

    @action(detail=True, methods=["post"])
    def toggle(self, request, pk=None):
        """Enable/disable automated collection for a source.

        Added in Phase 5: the Source Management page needs this.
        The model guard refuses enabling a source whose permission
        status is not Authorized / Public access permitted — the
        refusal comes back as a 400, never as a silent no-op.
        """
        source = self.get_object()
        source.is_enabled = not source.is_enabled
        try:
            source.save()
        except DjangoValidationError as exc:
            message = getattr(exc, "message_dict", {}).get(
                "is_enabled", [str(exc)]
            )[0]
            return Response(
                {"detail": message}, status=status.HTTP_400_BAD_REQUEST
            )
        return Response(SourceSerializer(source).data)


# --- bookmarks and applications ----------------------------------------------


class SavedJobViewSet(viewsets.ModelViewSet):
    queryset = SavedJob.objects.select_related("job").all()
    serializer_class = SavedJobSerializer
    pagination_class = StandardPagination
    http_method_names = ["get", "post", "delete", "head", "options"]


class ApplicationViewSet(viewsets.ModelViewSet):
    queryset = Application.objects.select_related("job").all()
    serializer_class = ApplicationSerializer
    pagination_class = StandardPagination
    http_method_names = ["get", "post", "patch", "delete", "head", "options"]


# --- dashboard ---------------------------------------------------------------


@api_view(["GET"])
def dashboard_statistics(request):
    """Dashboard totals for the frontend (§13)."""
    today = timezone.localdate()
    active = Job.objects.filter(is_active=True, is_expired=False)
    submitted_statuses = [
        ApplicationStatus.APPLIED.value,
        ApplicationStatus.INTERVIEW.value,
        ApplicationStatus.REJECTED.value,
        ApplicationStatus.SELECTED.value,
    ]
    last_sync = (
        Source.objects.filter(last_successful_sync__isnull=False).aggregate(
            latest=Max("last_successful_sync")
        )["latest"]
    )
    if last_sync is None:
        # No source has ever synced successfully: fall back to the newest
        # finished log row, if any.
        last_sync = (
            ScraperLog.objects.filter(finish_time__isnull=False).aggregate(
                latest=Max("finish_time")
            )["latest"]
        )
    return Response(
        {
            "total_jobs": Job.objects.count(),
            "jobs_added_today": Job.objects.filter(
                collected_at__date=today
            ).count(),
            "active_jobs": active.count(),
            "internships": active.filter(
                Q(job_type=JobType.INTERNSHIP.value)
                | Q(experience_level=ExperienceLevel.INTERNSHIP.value)
            ).count(),
            "fresher_jobs": active.filter(
                experience_level__in=[
                    ExperienceLevel.FRESHER.value,
                    ExperienceLevel.ENTRY_LEVEL.value,
                ]
            ).count(),
            "remote_jobs": active.filter(
                work_arrangement=WorkArrangement.REMOTE.value
            ).count(),
            "saved_jobs": SavedJob.objects.count(),
            "applications_submitted": Application.objects.filter(
                application_status__in=submitted_statuses
            ).count(),
            "last_sync": last_sync,
        }
    )


@api_view(["GET"])
def filter_metadata(request):
    """The filter lists, derived from the backend — never hardcoded
    in the frontend (see jobs.models.NEPALI_SOURCE_NAMES: a hardcoded
    frontend copy of the Nepali list hid three sources in Dec 2026).

    categories: JobCategory.choices, in model order.
    locations: the normalizer's NEPAL_CITIES (the parent cities
    normalize_location() can return) plus Remote and Unknown.
    nepali_sources: the Nepali-portal names, sorted.
    """
    return Response(
        {
            "categories": [value for value, _ in JobCategory.choices],
            "locations": [*NEPAL_CITIES, "Remote", "Unknown"],
            "work_arrangements": [
                value for value, _ in WorkArrangement.choices
            ],
            "job_types": [
                {"value": value, "label": label}
                for value, label in JobType.choices
            ],
            "experience_levels": [
                value for value, _ in ExperienceLevel.choices
            ],
            "application_statuses": [
                value for value, _ in ApplicationStatus.choices
            ],
            "log_statuses": [
                value for value, _ in ScraperLogStatus.choices
            ],
            "collectable_permissions": sorted(
                p.value for p in COLLECTABLE_PERMISSIONS
            ),
            "nepali_sources": sorted(NEPALI_SOURCE_NAMES),
        }
    )
