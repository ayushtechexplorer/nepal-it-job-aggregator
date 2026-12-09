"""Django settings for the Nepal IT Job Finder backend.

SQLite by default; set DATABASE_URL to switch to PostgreSQL later
(e.g. DATABASE_URL=postgres://user:pass@localhost:5432/jobfinder).
Secrets live in the repo-root .env file — never commit it.
"""

import os
import tempfile
from pathlib import Path
from urllib.parse import unquote, urlparse

from dotenv import load_dotenv

# backend/ is BASE_DIR; the repo root (with .env) is its parent.
BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR.parent / ".env")

SECRET_KEY = os.environ.get(
    "DJANGO_SECRET_KEY", "django-insecure-dev-only-change-me"
)
DEBUG = os.environ.get("DJANGO_DEBUG", "True").lower() in ("1", "true", "yes")

ALLOWED_HOSTS = [
    h.strip()
    for h in os.environ.get("DJANGO_ALLOWED_HOSTS", "127.0.0.1,localhost").split(",")
    if h.strip()
]

# The backend also serves the frontend page on the same port, so the site
# is same-origin and needs no CORS. In dev, allow the Cloudflare tunnel
# host so the public link (run-tunnel.bat) keeps working.
if DEBUG:
    ALLOWED_HOSTS += [".trycloudflare.com"]

# Frontend lives next to backend/; Django serves its single page and photos.
FRONTEND_DIR = BASE_DIR.parent / "frontend"
FRONTEND_IMAGES_DIR = FRONTEND_DIR / "public" / "images"

INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "rest_framework",
    "jobs",
    "api",
    "scheduler",
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]

ROOT_URLCONF = "config.urls"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.debug",
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
            ],
        },
    },
]

WSGI_APPLICATION = "config.wsgi.application"


def _database_from_url(url: str) -> dict:
    """Parse DATABASE_URL without an extra dependency.

    Supported: sqlite:///relative/path.db (relative to backend/),
    sqlite:////absolute/path.db, postgres:// and postgresql://.
    """
    parsed = urlparse(url)
    scheme = parsed.scheme
    if scheme == "sqlite":
        path = unquote(parsed.path)
        if path.startswith("//"):
            # sqlite:////absolute/path -> path is //absolute/path
            db_path = path[1:]
        else:
            # sqlite:///relative/path -> path is /relative/path,
            # relative to backend/
            db_path = str(BASE_DIR / path.lstrip("/"))
        return {"ENGINE": "django.db.backends.sqlite3", "NAME": db_path}
    if scheme in ("postgres", "postgresql"):
        return {
            "ENGINE": "django.db.backends.postgresql",
            "NAME": unquote(parsed.path.lstrip("/")),
            "USER": unquote(parsed.username or ""),
            "PASSWORD": unquote(parsed.password or ""),
            "HOST": parsed.hostname or "",
            "PORT": str(parsed.port or ""),
        }
    raise ValueError(f"Unsupported DATABASE_URL scheme: {scheme!r}")


DATABASES = {
    "default": _database_from_url(
        os.environ.get("DATABASE_URL", "sqlite:///db.sqlite3")
    )
}

AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator"},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]

LANGUAGE_CODE = "en-us"
TIME_ZONE = os.environ.get("SCHEDULER_TIMEZONE", "Asia/Kathmandu")
USE_I18N = True
USE_TZ = True

STATIC_URL = "static/"

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

REST_FRAMEWORK = {
    "DEFAULT_PAGINATION_CLASS": "rest_framework.pagination.PageNumberPagination",
    "PAGE_SIZE": 20,
}

# Scheduler (Phase 6). A listing missing from its source counts as
# unavailable only after this many consecutive successful checks
# without seeing it (architecture §8; default 3).
JOB_MISSING_CHECKS_BEFORE_INACTIVE = int(
    os.environ.get("JOB_MISSING_CHECKS_BEFORE_INACTIVE", "3")
)

# Directory for the run_scheduler process lock file (one scheduler
# process at a time). Overridable for tests via SCHEDULER_LOCK_DIR.
SCHEDULER_LOCK_DIR = os.environ.get(
    "SCHEDULER_LOCK_DIR",
    str(Path(tempfile.gettempdir()) / "nepal-it-job-finder"),
)
