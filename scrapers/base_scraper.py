"""Common scraper interface and shared behaviour
(docs/architecture.md §5).

Every scraper must: check the Source is enabled AND permitted; respect
robots.txt and the source's stated limits; use timeouts; handle network
errors with one conservative retry; extract only available and permitted
information; never bypass anti-bot, CAPTCHA, auth, or rate limits; on a
block, stop, record ``status=blocked`` in ScraperLog, and disable the
Source row pending review.
"""

from __future__ import annotations

import time
from urllib.parse import urlparse

import requests
from django.core.exceptions import ValidationError
from django.utils import timezone

from jobs.models import (
    COLLECTABLE_PERMISSIONS,
    Job,
    ScraperLog,
    ScraperLogStatus,
    Source,
)
from scrapers import deduplicator, normalizer

# Conservative defaults (architecture §5): 10s connect / 30s read,
# at least 1s between requests, one retry for transient errors only.
CONNECT_TIMEOUT = 10
READ_TIMEOUT = 30
REQUEST_DELAY_SECONDS = 1.0
MAX_RETRIES = 1


class ScraperError(Exception):
    """Base class for scraper failures."""


class BlockedError(ScraperError):
    """The source blocked automated access (403/429, robots, CAPTCHA)."""


class InvalidJobError(ScraperError):
    """A collected listing failed validation and is skipped."""


class SourceNotCollectable(ScraperError):
    """The source's permission status forbids automated collection."""


class SourceDisabled(ScraperError):
    """The source row is switched off."""


class SourceNotRegistered(ScraperError):
    """No scraper is registered for this source name."""


class BaseScraper:
    """One sync: fetch -> parse -> normalize -> validate -> dedup -> save.

    Subclasses set the class attributes below and implement
    :meth:`fetch_jobs` and :meth:`parse_job`.
    """

    # --- subclass configuration -------------------------------------------
    source_name: str = ""
    source_type: str = "official_api"
    base_url: str = ""
    collection_method: str = ""
    # Permission verdict from docs/source-inventory.md. The collect
    # command only auto-creates a Source row when this is collectable.
    permission_status: str = "Unknown"
    # Visible credit the source's terms require (licence condition).
    attribution: str = ""
    attribution_url: str = ""
    # Minutes between scheduled syncs for a newly created Source row.
    # Remotive overrides this to 360 (its terms allow max 4 calls/day).
    default_collection_interval: int = 60

    request_delay: float = REQUEST_DELAY_SECONDS
    max_retries: int = MAX_RETRIES
    # Slow servers may need a longer read timeout (JobsNepal: 60s).
    connect_timeout: int = CONNECT_TIMEOUT
    read_timeout: int = READ_TIMEOUT

    USER_AGENT = (
        "NepalITJobFinder/0.1 (local personal job aggregator; "
        "collects only from permitted sources)"
    )

    def __init__(self, source: Source, dry_run: bool = False):
        self.source = source
        self.dry_run = dry_run
        self.session = requests.Session()

    # --- interface (subclasses implement fetch_jobs / parse_job) ----------

    def fetch_jobs(self) -> list:
        """One sync: return raw listing payloads from the source."""
        raise NotImplementedError

    def parse_job(self, raw) -> dict:
        """Raw payload -> dict of Job fields (unnormalized)."""
        raise NotImplementedError

    # --- shared steps ------------------------------------------------------

    def normalize_job(self, data: dict) -> dict:
        """Apply the normalizer rules; never invent missing fields."""
        title = (data.get("title") or "").strip()
        description = data.get("description") or ""
        requirements = data.get("requirements") or ""
        text = f"{title} {description} {requirements}"
        data["normalized_title"] = normalizer.normalize_title(title)
        data["required_skills"] = normalizer.extract_skills(text)
        category, confidence = normalizer.classify_with_confidence(
            title,
            description,
            data["required_skills"],
            requirements,
        )
        data["job_category"] = category
        data["classification_confidence"] = confidence
        data["experience_level"] = normalizer.classify_experience(
            title, requirements, data.get("seniority")
        )
        # Sources have no separate requirements field: scrapers copy the
        # full description here so classification can read it. Never store
        # that copy — the details page would show the same text twice.
        if (data.get("requirements") or "") == (data.get("description") or ""):
            data["requirements"] = ""
        data["job_type"] = normalizer.classify_job_type(
            data.get("employment_type"), title
        )
        raw_location = data.get("location") or ""
        data["work_arrangement"] = normalizer.classify_work_arrangement(
            raw_location, description
        )
        # The original location text is preserved for the job details
        # page; ``location`` holds the parent city for the filter.
        data["original_location"] = raw_location
        data["location"] = normalizer.normalize_location(raw_location)
        minimum, maximum, currency = normalizer.parse_salary(
            data.get("salary_min"), data.get("salary_max"),
            data.get("salary_currency"),
        )
        data["salary_min"] = minimum
        data["salary_max"] = maximum
        data["salary_currency"] = currency
        data["posted_date"] = normalizer.parse_date(data.get("posted_date"))
        data["deadline"] = normalizer.parse_date(data.get("deadline"))
        return data

    def validate_job(self, data: dict) -> None:
        """Required fields, valid URLs, sane values — else InvalidJobError."""
        if not (data.get("title") or "").strip():
            raise InvalidJobError("missing title")
        if not (data.get("company_name") or "").strip():
            raise InvalidJobError("missing company name")
        for field in ("application_url", "original_job_url"):
            url = data.get(field)
            if url:
                parsed = urlparse(str(url).strip())
                if parsed.scheme not in ("http", "https") or not parsed.netloc:
                    raise InvalidJobError(f"invalid {field}: {url!r}")
                if len(str(url)) > 1000:
                    raise InvalidJobError(f"{field} too long")
        minimum, maximum = data.get("salary_min"), data.get("salary_max")
        if minimum is not None and minimum < 0:
            raise InvalidJobError("negative salary_min")
        if maximum is not None and maximum < 0:
            raise InvalidJobError("negative salary_max")
        if minimum is not None and maximum is not None and minimum > maximum:
            raise InvalidJobError("salary_min above salary_max")
        # A posted date in the future is a source error, not a real listing.
        posted = data.get("posted_date")
        if posted is not None and posted > timezone.localdate():
            raise InvalidJobError(f"posted_date in the future: {posted}")

    # --- HTTP ---------------------------------------------------------------

    def _sleep_delay(self) -> None:
        if self.request_delay > 0:
            time.sleep(self.request_delay)

    def _request(
        self, url: str, params: dict | None = None, accept: str = "application/json"
    ):
        """One GET with timeout, one retry for transient errors only.

        403/429 raise BlockedError immediately (never retried).
        Returns the raw response; callers decode it.
        """
        self._sleep_delay()
        last_error: Exception | None = None
        for attempt in range(self.max_retries + 1):
            try:
                response = self.session.get(
                    url,
                    params=params,
                    timeout=(self.connect_timeout, self.read_timeout),
                    headers={
                        "User-Agent": self.USER_AGENT,
                        "Accept": accept,
                    },
                )
            except (requests.ConnectionError, requests.Timeout) as exc:
                last_error = exc
                if attempt < self.max_retries:
                    continue
                raise
            if response.status_code in (403, 429):
                retry_after = response.headers.get("Retry-After", "")
                raise BlockedError(
                    f"HTTP {response.status_code} from {url}"
                    + (f" (Retry-After: {retry_after}s)" if retry_after else "")
                )
            if response.status_code >= 500:
                last_error = requests.HTTPError(
                    f"HTTP {response.status_code} from {url}", response=response
                )
                if attempt < self.max_retries:
                    continue
                raise last_error
            if response.status_code >= 400:
                raise requests.HTTPError(
                    f"HTTP {response.status_code} from {url}", response=response
                )
            return response
        raise last_error  # pragma: no cover - loop always raises first

    def _get(self, url: str, params: dict | None = None) -> dict:
        """One JSON GET (see _request for the retry/block rules)."""
        try:
            return self._request(url, params).json()
        except ValueError as exc:
            raise ScraperError(f"non-JSON response from {url}: {exc}") from exc

    def _get_text(
        self, url: str, params: dict | None = None, accept: str = "text/html"
    ) -> str:
        """One GET returning raw text (RSS / HTML sources).

        Same timeout, retry, and block semantics as _get; only the
        decoding differs.
        """
        return self._request(url, params, accept=accept).text

    # --- permission guards ---------------------------------------------------

    def _check_permitted(self) -> None:
        """Refuse before any network call when collection is forbidden."""
        if self.source.permission_status not in COLLECTABLE_PERMISSIONS:
            raise SourceNotCollectable(
                f"{self.source.source_name} has permission status "
                f"{self.source.permission_status!r}; automated collection "
                "is not permitted."
            )
        if not self.source.is_enabled:
            raise SourceDisabled(
                f"{self.source.source_name} is disabled; enable it in the "
                "admin before collecting."
            )

    def _disable_source(self, reason: str) -> None:
        """Switch a blocked source off pending human review."""
        self.source.is_enabled = False
        self.source.last_error = reason[:500]
        self.source.save(update_fields=["is_enabled", "last_error"])

    # --- the full run --------------------------------------------------------

    def collect(self) -> dict:
        """Run one collection; always writes a ScraperLog row (unless dry)."""
        started = timezone.now()
        result = {
            "status": ScraperLogStatus.SKIPPED,
            "jobs_found": 0,
            "jobs_added": 0,
            "duplicates_found": 0,
            "errors": 0,
            "error_message": "",
            # True only when the fetch walked the source's whole listing
            # set (set by the scraper via _fetch_complete). The Phase 6
            # scheduler applies the disappeared-listing sweep only on a
            # complete run — a bounded page walk cannot prove a listing
            # is gone.
            "complete": False,
        }
        log = None
        if not self.dry_run:
            log = ScraperLog.objects.create(
                source=self.source, start_time=started,
                status=ScraperLogStatus.SKIPPED,
            )
        try:
            self._check_permitted()
            raw_jobs = self.fetch_jobs()
            result["complete"] = bool(getattr(self, "_fetch_complete", False))
        except (SourceNotCollectable, SourceDisabled) as exc:
            result.update(status=ScraperLogStatus.SKIPPED, error_message=str(exc))
            return self._finish(log, result, started)
        except BlockedError as exc:
            self._disable_source(str(exc))
            result.update(status=ScraperLogStatus.BLOCKED, error_message=str(exc))
            return self._finish(log, result, started)
        except Exception as exc:  # network failure, bad payload, ...
            result.update(
                status=ScraperLogStatus.FAILED,
                errors=1,
                error_message=str(exc)[:500],
            )
            return self._finish(log, result, started)

        for raw in raw_jobs:
            result["jobs_found"] += 1
            try:
                data = self.normalize_job(self.parse_job(raw))
                self.validate_job(data)
            except Exception as exc:
                # One malformed listing must never kill the whole run.
                result["errors"] += 1
                if not result["error_message"]:
                    result["error_message"] = str(exc)[:500]
                continue
            if self.dry_run:
                continue
            existing, kind = deduplicator.find_duplicate(data, self.source_name)
            if existing is not None:
                self._update_seen(existing, data)
                result["duplicates_found"] += 1
                continue
            self._save_job(data)
            result["jobs_added"] += 1

        if result["errors"] and result["jobs_added"] == 0 and result["duplicates_found"] == 0:
            result["status"] = ScraperLogStatus.FAILED
        elif result["errors"]:
            result["status"] = ScraperLogStatus.PARTIAL
        else:
            result["status"] = ScraperLogStatus.SUCCESS
        return self._finish(log, result, started)

    def _update_seen(self, job: Job, data: dict) -> None:
        """A re-seen listing: refresh last_seen_at and changed fields."""
        changed = ["last_seen_at"]
        job.last_seen_at = timezone.now()
        if not job.is_active:
            job.is_active = True
            changed.append("is_active")
        for field in ("title", "description", "deadline",
                      "salary_min", "salary_max", "salary_currency"):
            new_value = data.get(field)
            if new_value not in (None, "") and getattr(job, field) != new_value:
                setattr(job, field, new_value)
                changed.append(field)
        job.save(update_fields=list(dict.fromkeys(changed)))
        job.refresh_expiry_status()
        if job.source_name != self.source_name:
            deduplicator.record_cross_source_link(job, data, self.source_name)

    def _save_job(self, data: dict) -> Job:
        """Insert one validated, normalized, de-duplicated listing."""
        job = Job(
            title=data["title"],
            company_name=data["company_name"],
            normalized_title=data["normalized_title"],
            job_category=data["job_category"],
            classification_confidence=data.get("classification_confidence", "low"),
            job_type=data["job_type"],
            experience_level=data["experience_level"],
            location=data.get("location") or "",
            original_location=data.get("original_location") or "",
            work_arrangement=data["work_arrangement"],
            description=data.get("description") or "",
            requirements=data.get("requirements") or "",
            required_skills=data.get("required_skills") or [],
            salary_min=data.get("salary_min"),
            salary_max=data.get("salary_max"),
            salary_currency=data.get("salary_currency") or "",
            application_url=data.get("application_url"),
            original_job_url=deduplicator.canonical_url(
                data.get("original_job_url")
            ),
            source_name=self.source_name,
            source_job_id=data.get("source_job_id"),
            posted_date=data.get("posted_date"),
            deadline=data.get("deadline"),
        )
        job.save()
        return job

    def _finish(self, log, result: dict, started) -> dict:
        """Write the ScraperLog row and Source counters; return the result."""
        finished = timezone.now()
        if log is not None:
            log.status = result["status"]
            log.finish_time = finished
            log.jobs_found = result["jobs_found"]
            log.jobs_added = result["jobs_added"]
            log.duplicates_found = result["duplicates_found"]
            log.errors = result["errors"]
            log.error_message = result["error_message"]
            log.save()
        if not self.dry_run:
            self.source.last_checked_at = finished
            self.source.total_jobs_found += result["jobs_found"]
            self.source.total_jobs_added += result["jobs_added"]
            if result["status"] in (
                ScraperLogStatus.SUCCESS,
                ScraperLogStatus.PARTIAL,
            ):
                self.source.last_successful_sync = finished
                self.source.last_error = ""
            elif result["status"] == ScraperLogStatus.FAILED:
                self.source.last_error = result["error_message"]
            self.source.save(
                update_fields=[
                    "last_checked_at", "total_jobs_found", "total_jobs_added",
                    "last_successful_sync", "last_error",
                ]
            )
        result["duration_seconds"] = (finished - started).total_seconds()
        return result
