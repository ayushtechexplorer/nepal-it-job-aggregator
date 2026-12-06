"""Normalization rules for collected job listings.

Pure functions, unit-tested with fixtures — never tested against live
sites (see docs/architecture.md §3).

Rules:
- Titles: strip, collapse whitespace, lowercase, unify common variants
  ("Dev" -> "Developer", "Sr." -> "Senior"). The raw title is never
  rewritten; only ``normalized_title`` carries the cleaned form.
- Category: keyword rules over title + description, in the order
  Web Development, Software Development, Python and Backend, AI and Data,
  Other IT Roles. A title containing "developer" is NOT automatically
  software development — bare "developer" matches no category.
- Experience: rules over title + requirements text (+ the source's
  seniority field when present). Unclear -> "Not specified"; never label
  a job fresher-friendly just because it says "Developer".
- Location: Nepal city mapping; remote jobs are classified separately.
- Skills: matched against a fixed vocabulary; only skills actually
  present in the text are stored.
- Salary/dates: only when the source states them; never invented,
  never defaulted to today.
"""

from __future__ import annotations

import re
from datetime import date, datetime, timezone

from jobs.models import (
    ExperienceLevel,
    JobCategory,
    JobType,
    WorkArrangement,
)

def plain_text(html: str) -> str:
    """Sanitized HTML/markdown description -> plain text, whitespace
    collapsed. Shared by the scrapers that receive HTML descriptions."""
    if not html:
        return ""
    from bs4 import BeautifulSoup

    soup = BeautifulSoup(html, "html.parser")
    return " ".join(soup.get_text(separator=" ").split())


# ---------------------------------------------------------------------------
# Titles
# ---------------------------------------------------------------------------

_TITLE_VARIANTS = {
    "dev": "developer",
    "dev.": "developer",
    "eng": "engineer",
    "eng.": "engineer",
    "sr": "senior",
    "sr.": "senior",
    "jr": "junior",
    "jr.": "junior",
    "front end": "frontend",
    "front-end": "frontend",
    "back end": "backend",
    "back-end": "backend",
    "full-stack": "full stack",
}


def normalize_title(title: str) -> str:
    """Cleaned, lowercased title with common variants unified."""
    text = " ".join((title or "").split()).lower()
    # Longest variants first, so "sr." wins over "sr" (a trailing dot
    # is not a word character, so \b would not match after it).
    for variant, canonical in sorted(
        _TITLE_VARIANTS.items(), key=lambda item: -len(item[0])
    ):
        text = re.sub(rf"(?<!\w){re.escape(variant)}(?!\w)", canonical, text)
    return " ".join(text.split())


# ---------------------------------------------------------------------------
# Categories
# ---------------------------------------------------------------------------

# Keyword phrases per category, checked in this order (architecture §3).
# The sets are deliberately disjoint where the master prompt draws a line:
# "Backend Developer" is Web Development, "Backend Engineer" is
# Python and Backend; bare "developer" matches nothing.
_CATEGORY_KEYWORDS: dict[str, tuple[str, ...]] = {
    JobCategory.WEB_DEVELOPMENT: (
        "web developer",
        "frontend",
        "front-end",
        "front end developer",
        "full stack",
        "full-stack",
        "react",
        "angular",
        "vue",
        "javascript",
        "typescript",
        "node.js",
        "node js",
        "php",
        "laravel",
        "html",
        "css",
        "backend developer",
        "back-end developer",
        "web designer",
    ),
    JobCategory.SOFTWARE_DEVELOPMENT: (
        "software engineer",
        "software developer",
        "application developer",
        "application engineer",
        "mobile developer",
        "mobile app",
        "android",
        "ios",
        "desktop application",
        "java",
        "kotlin",
        "swift",
        "golang",
        "rust",
        "c++",
        "c#",
        ".net",
        "spring boot",
    ),
    JobCategory.PYTHON_AND_BACKEND: (
        "python",
        "django",
        "fastapi",
        "flask",
        "backend engineer",
        "api developer",
        "api engineer",
        "rest api",
    ),
    JobCategory.AI_AND_DATA: (
        "machine learning",
        "data scientist",
        "data analyst",
        "data engineer",
        "nlp",
        "natural language",
        "computer vision",
        "deep learning",
        "artificial intelligence",
        "ai engineer",
        "ml engineer",
        "data science",
        "tensorflow",
        "pytorch",
    ),
}

# Keywords for the "Other IT Roles" bucket (UI/UX, QA, DevOps, ...).
_OTHER_IT_KEYWORDS = (
    "ui/ux",
    "ux designer",
    "ui designer",
    "graphic designer",
    "qa engineer",
    "quality assurance",
    "tester",
    "software testing",
    "qa testing",
    "devops",
    "cloud engineer",
    "cyber",
    "security analyst",
    "it consultant",
    "seo",
    "technical writer",
    "content writer",
    "support engineer",
    "system administrator",
    "network administrator",
    "it support",
    "product designer",
)

# Himalayas-style category slugs that count as IT, as phrases.
# Deliberately phrases, not single short words: bare "ai" / "it" /
# "support" / "data" match inside slugs like "Chat-Support-Specialist"
# or "AI-Content-Moderation", which are not IT roles. Slugs are
# normalized (hyphens -> spaces) before matching.
_IT_SOURCE_CATEGORY_PHRASES = (
    "software engineer",
    "software architect",
    "software",
    "developer",
    "development",
    "data analyst",
    "data scientist",
    "data engineer",
    "data science",
    "designer",
    "design",
    "devops",
    "product",
    "machine learning",
    "security",
    "cloud",
    "network",
    "system administrator",
    "seo",
    "ui",
    "ux",
    "frontend",
    "backend",
    "full stack",
    "mobile",
    "qa engineer",
    "software tester",
    "support engineer",
    "it support",
    "ai engineer",
)


# Phrases in a listing's text that explicitly restrict the role to a
# region outside Nepal (US-only, Europe-only, ...). Used by the
# remote-feed scrapers (Remote OK, Working Nomads, We Work Remotely),
# whose feeds carry no structured Nepal-eligibility field — the
# description text is the only signal. Only explicit restrictions
# count; a missing location is NOT a restriction (the Himalayas
# precedent: an unrestricted listing is a worldwide one).
_REGION_RESTRICTION_PHRASES = (
    "authorized to work in the united states",
    "authorised to work in the united states",
    "must be authorized to work in the us",
    "must be authorised to work in the us",
    "us only",
    "usa only",
    "united states only",
    "europe only",
    "eu only",
    "uk only",
    "united kingdom only",
    "canada only",
    "australia only",
    "germany only",
    "latam only",
    "latin america only",
    "location: latam",
    "ubicación: latam",
    "ubicacion: latam",
    "must be based in the united states",
    "must be based in the us",
    "must reside in the united states",
    "residency in the united states",
    "residency in germany",
)


def has_region_restriction(text: str) -> bool:
    """True when the text explicitly restricts the role to a region
    outside Nepal. Word-boundary matched, so "focus only" does not
    trigger "us only"."""
    lowered = (text or "").lower()
    return any(_contains(lowered, phrase) for phrase in _REGION_RESTRICTION_PHRASES)


def _contains(text: str, phrase: str) -> bool:
    """Word-boundary match of a (possibly multi-word) phrase."""
    return re.search(rf"\b{re.escape(phrase)}\b", text) is not None


def classify_category(title: str, description: str = "") -> str:
    """Category from title + description, first matching rule wins."""
    text = f"{title or ''} {description or ''}".lower()
    for category, keywords in _CATEGORY_KEYWORDS.items():
        if any(_contains(text, kw) for kw in keywords):
            return category
    return JobCategory.OTHER_IT_ROLES


def is_it_job(
    title: str,
    description: str = "",
    source_categories: list[str] | None = None,
    skills: list[str] | None = None,
) -> bool:
    """True when a listing is an IT role at all.

    A listing counts as IT when its category is one of the four tech
    categories, when IT skills were found in its text, when its title
    matches an Other-IT-Roles keyword, or when the source filed it under
    an IT category. Plain non-IT roles (marketing, sales, content) fail.
    """
    if classify_category(title, description) != JobCategory.OTHER_IT_ROLES:
        return True
    if skills:
        return True
    text = f"{title or ''} {description or ''}".lower()
    if any(_contains(text, kw) for kw in _OTHER_IT_KEYWORDS):
        return True
    for category in source_categories or []:
        # Slugs like "Software-Engineer" -> "software engineer".
        normalized = category.lower().replace("-", " ").replace("_", " ")
        if any(_contains(normalized, phrase) for phrase in _IT_SOURCE_CATEGORY_PHRASES):
            return True
    return False


# ---------------------------------------------------------------------------
# Experience level
# ---------------------------------------------------------------------------

_SENIORITY_MAP = {
    "intern": ExperienceLevel.INTERNSHIP,
    "internship": ExperienceLevel.INTERNSHIP,
    "entry": ExperienceLevel.ENTRY_LEVEL,
    "entry-level": ExperienceLevel.ENTRY_LEVEL,
    "junior": ExperienceLevel.JUNIOR,
    "mid": ExperienceLevel.MID_LEVEL,
    "senior": ExperienceLevel.SENIOR,
}

# Lowest = most junior. A job open to several seniority levels is
# classified by its lowest bar (what a fresher cares about).
_SENIORITY_RANK = {
    "intern": 0,
    "internship": 0,
    "fresher": 1,
    "entry": 2,
    "entry-level": 2,
    "junior": 3,
    "mid": 4,
    "senior": 5,
}


def _coerce_seniority(seniority) -> str:
    """Seniority as one lowercase key.

    The live API returns a LIST (e.g. ["Junior", "Mid"]); a single
    string is also accepted. For a list, the most junior level wins.
    """
    if isinstance(seniority, (list, tuple)):
        keys = [
            str(item).strip().lower()
            for item in seniority
            if str(item).strip().lower() in _SENIORITY_RANK
        ]
        return min(keys, key=lambda key: _SENIORITY_RANK[key]) if keys else ""
    return (seniority or "").strip().lower()

_YEARS_RE = re.compile(
    r"(\d+)\s*(?:\+)?\s*(?:[-–]|to)?\s*(\d+)?\s*\+?\s*years?",
    re.IGNORECASE,
)


def _max_years_required(text: str) -> int | None:
    """Highest years-of-experience figure mentioned, or None."""
    found = []
    for low, high in _YEARS_RE.findall(text):
        found.append(int(high) if high else int(low))
    return max(found) if found else None


def classify_experience(
    title: str,
    requirements: str = "",
    seniority: str | None = None,
) -> str:
    """Experience level from title + requirements (+ seniority field)."""
    text = f"{title or ''} {requirements or ''}".lower()
    seniority = _coerce_seniority(seniority)

    if re.search(r"\bintern(ship)?\b", text) or seniority in ("intern", "internship"):
        return ExperienceLevel.INTERNSHIP
    if _contains(text, "junior") or seniority == "junior":
        return ExperienceLevel.JUNIOR
    if (
        _contains(text, "senior")
        or _contains(text, "lead")
        or _contains(text, "principal")
        or _contains(text, "staff")
        or seniority == "senior"
    ):
        return ExperienceLevel.SENIOR
    if re.search(r"\bmid[\s-]?level\b", text) or seniority == "mid":
        return ExperienceLevel.MID_LEVEL
    if (
        _contains(text, "fresher")
        or _contains(text, "freshers")
        or _contains(text, "fresh graduate")
        or _contains(text, "no experience")
        or seniority == "fresher"
        or re.search(r"\b0\s*[-–]\s*1\s*years?\b", text)
        or re.search(r"\b0\s*to\s*1\s*years?\b", text)
    ):
        return ExperienceLevel.FRESHER
    if _contains(text, "entry level") or _contains(text, "entry-level"):
        return ExperienceLevel.ENTRY_LEVEL
    if seniority in ("entry", "entry-level"):
        return ExperienceLevel.ENTRY_LEVEL

    years = _max_years_required(text)
    if years is not None:
        if years >= 5:
            return ExperienceLevel.EXPERIENCED
        if years >= 3:
            return ExperienceLevel.MID_LEVEL
        if years >= 1:
            return ExperienceLevel.JUNIOR
        return ExperienceLevel.FRESHER
    return ExperienceLevel.NOT_SPECIFIED


# ---------------------------------------------------------------------------
# Job type and work arrangement
# ---------------------------------------------------------------------------

_JOB_TYPE_MAP = {
    "full-time": JobType.FULL_TIME,
    "full time": JobType.FULL_TIME,
    "part-time": JobType.PART_TIME,
    "part time": JobType.PART_TIME,
    "contract": JobType.CONTRACT,
    "freelance": JobType.CONTRACT,
    "temporary": JobType.CONTRACT,
    "internship": JobType.INTERNSHIP,
    "intern": JobType.INTERNSHIP,
}


def classify_job_type(employment_type: str | None, title: str = "") -> str:
    """Employment type from the source value, falling back to the title."""
    value = (employment_type or "").strip().lower()
    if value in _JOB_TYPE_MAP:
        return _JOB_TYPE_MAP[value]
    if re.search(r"\bintern(ship)?\b", (title or "").lower()):
        return JobType.INTERNSHIP
    return JobType.NOT_SPECIFIED


def classify_work_arrangement(
    location_text: str = "", description: str = ""
) -> str:
    """On-site / Hybrid / Remote from location + description text."""
    text = f"{location_text or ''} {description or ''}".lower()
    if _contains(text, "remote"):
        return WorkArrangement.REMOTE
    if _contains(text, "hybrid"):
        return WorkArrangement.HYBRID
    if _contains(text, "on-site") or _contains(text, "onsite"):
        return WorkArrangement.ON_SITE
    return WorkArrangement.NOT_SPECIFIED


# ---------------------------------------------------------------------------
# Locations
# ---------------------------------------------------------------------------

NEPAL_CITIES = (
    "Kathmandu",
    "Lalitpur",
    "Bhaktapur",
    "Pokhara",
    "Butwal",
    "Biratnagar",
    "Chitwan",
    "Dharan",
)


def normalize_location(location: str) -> str:
    """Map a location to a Nepal city, or keep the raw text."""
    text = (location or "").strip()
    for city in NEPAL_CITIES:
        if re.search(rf"\b{re.escape(city)}\b", text, re.IGNORECASE):
            return city
    lowered = text.lower()
    if "nepal" in lowered:
        return "Nepal - Other"
    return text


# ---------------------------------------------------------------------------
# Skills
# ---------------------------------------------------------------------------

# Fixed vocabulary; only skills actually present in the text are stored.
# "Go" is matched case-sensitively — lowercase "go" is usually a verb.
SKILL_VOCABULARY: tuple[str, ...] = (
    "Python",
    "Django",
    "FastAPI",
    "Flask",
    "React",
    "Node.js",
    "JavaScript",
    "TypeScript",
    "Vue.js",
    "Angular",
    "Next.js",
    "PHP",
    "Laravel",
    "Java",
    "Kotlin",
    "Swift",
    "Go",
    "Rust",
    "C++",
    "C#",
    "Ruby",
    ".NET",
    "SQL",
    "PostgreSQL",
    "MySQL",
    "MongoDB",
    "Redis",
    "Docker",
    "Kubernetes",
    "AWS",
    "Azure",
    "Google Cloud",
    "Git",
    "GitHub",
    "HTML",
    "CSS",
    "Tailwind CSS",
    "REST API",
    "GraphQL",
    "TensorFlow",
    "PyTorch",
    "Pandas",
    "NumPy",
    "Scikit-learn",
    "NLP",
    "Computer Vision",
    "Figma",
    "WordPress",
    "Linux",
    "Jenkins",
    "Terraform",
    "Express.js",
    "NestJS",
    "Spring Boot",
    "Selenium",
    "Cypress",
    "Jest",
    "Playwright",
)


def extract_skills(text: str) -> list[str]:
    """Skills from the vocabulary actually present in the text."""
    found: list[str] = []
    for skill in SKILL_VOCABULARY:
        pattern = rf"\b{re.escape(skill)}\b"
        flags = 0 if skill == "Go" else re.IGNORECASE
        if re.search(pattern, text or "", flags):
            found.append(skill)
    return found


# ---------------------------------------------------------------------------
# Salary and dates
# ---------------------------------------------------------------------------


def parse_salary(
    salary_min, salary_max, currency: str | None
) -> tuple:
    """Salary only when the source states it; currency as stated.

    Returns (min, max, currency). Non-numeric or inverted values are
    dropped rather than invented.
    """
    try:
        minimum = float(salary_min) if salary_min is not None else None
    except (TypeError, ValueError):
        minimum = None
    try:
        maximum = float(salary_max) if salary_max is not None else None
    except (TypeError, ValueError):
        maximum = None
    if minimum is not None and maximum is not None and minimum > maximum:
        minimum, maximum = maximum, minimum
    code = (currency or "").strip().upper()
    if len(code) != 3:
        code = ""
    return minimum, maximum, code


def parse_date(value) -> date | None:
    """A date from a Unix timestamp, ISO string, or date — never today."""
    if value is None or value == "":
        return None
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    if isinstance(value, (int, float)):
        # Milliseconds (13 digits) vs seconds (10 digits).
        timestamp = value / 1000 if value > 10**12 else value
        try:
            return datetime.fromtimestamp(timestamp, tz=timezone.utc).date()
        except (ValueError, OverflowError, OSError):
            return None
    if isinstance(value, str):
        text = value.strip()
        for fmt in ("%Y-%m-%d", "%Y/%m/%d", "%d-%m-%Y", "%d %b %Y", "%d %B %Y",
                    "%d %b, %Y", "%d %B, %Y"):
            try:
                return datetime.strptime(text, fmt).date()
            except ValueError:
                continue
        try:
            return datetime.fromisoformat(text.replace("Z", "+00:00")).date()
        except ValueError:
            return None
    return None
