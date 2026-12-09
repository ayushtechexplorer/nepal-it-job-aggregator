"""Normalization rules for collected job listings.

Pure functions, unit-tested with fixtures — never tested against live
sites (see docs/architecture.md §3).

Rules:
- Titles: strip, collapse whitespace, lowercase, unify common variants
  ("Dev" -> "Developer", "Sr." -> "Senior"). The raw title is never
  rewritten; only ``normalized_title`` carries the cleaned form.
- Category: keyword rules over title + description + required
  skills + responsibilities, in the order Mobile App Development,
  QA & Testing, AI & Data, DevOps & Cloud,
  Cybersecurity & Networking, UI/UX & Graphic Design,
  Web Development, Software Development, Other IT Roles. Three
  passes, title first: (1) a role phrase in the title; (2) a role
  phrase restated in the description ("We are hiring a DevOps
  Engineer..."); (3) tech-combination rules over the description,
  only when the title is a generic tech word ("Developer",
  "Engineer", "Intern") and the title is not a non-tech role
  ("Sales Engineer", "Marketing Manager", "Project Coordinator"
  never reach pass 2 or 3 — a sales job whose product description
  mentions "security" or "cloud" is not a security or cloud job).
  A title that names a role is never overridden by a passing
  mention in the description. A title containing "developer" is
  NOT automatically software development — bare "developer"
  matches no category. Tech combinations decide pass 3:
  Python+Django/Flask/FastAPI -> Web, Python+TensorFlow/PyTorch/
  Pandas/NumPy/scikit-learn -> AI & Data, Python+Selenium/PyTest
  -> QA; Python alone is never Web by itself. A technology
  mentioned only as a preferred/additional skill never decides
  the category. ``classify_with_confidence`` returns the category
  plus high/medium/low confidence; ``classify_category`` is the
  category-only wrapper used by the scrapers.
- Experience: rules over title + requirements text (+ the source's
  seniority field when present). Unclear -> "Not specified"; never label
  a job fresher-friendly just because it says "Developer".
- Location: Nepal area -> parent-city mapping (Lalitpur and
  Bhaktapur are their own cities, NOT merged into Kathmandu);
  remote jobs are classified separately, never as Kathmandu.
  Missing/unclear -> "Unknown".
- Work arrangement: explicit signals only ("work from home" /
  "fully remote" -> Remote; office days -> Hybrid; "office-based"
  -> On-site). "Online interview" / "apply online" are NOT remote
  signals. Nothing determines it -> "Unknown", never guessed.
- Skills: matched against a fixed vocabulary; only skills actually
  present in the text are stored.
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
    ClassificationConfidence,
    ExperienceLevel,
    JobCategory,
    JobType,
    WorkArrangement,
)

_BLOCK_TAGS = (
    "p", "div", "section", "article", "blockquote",
    "h1", "h2", "h3", "h4", "h5", "h6",
    "li", "ul", "ol", "tr", "br", "hr",
)


def plain_text(html: str) -> str:
    """Sanitized HTML/markdown description -> plain text that keeps the
    source's structure: one line per block, "- " before list items.
    Inline tags are space-joined, so a single paragraph still comes back
    as one line. Shared by the scrapers that receive HTML descriptions."""
    if not html:
        return ""
    from bs4 import BeautifulSoup, NavigableString

    soup = BeautifulSoup(html, "html.parser")
    for tag in soup(["script", "style"]):
        tag.decompose()
    # Whitespace-only text nodes (newlines between tags in the source
    # HTML) would split lines and break the "- " list markers, so they
    # become a single space; real line breaks come from the block tags.
    for node in list(soup.find_all(string=True)):
        if isinstance(node, NavigableString) and not node.strip():
            node.replace_with(" ")
    for li in soup.find_all("li"):
        li.insert(0, "- ")
    for tag in soup.find_all(_BLOCK_TAGS):
        tag.insert_after("\n")
    lines = []
    for raw in soup.get_text(separator="").split("\n"):
        line = " ".join(raw.split())
        if line:
            lines.append(line)
    return "\n".join(lines)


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
# Specific categories first, Software Development last/general, so
# "Flutter Developer" goes to Mobile, "Data Engineer" to Data,
# "QA Engineer" to QA, "DevOps Engineer" to DevOps, "Security Engineer"
# to Cybersecurity, "Network Engineer" to Networking, "Game Developer"
# to Game — never to Software just because the title says "Developer"
# or "Engineer". Bare "developer" matches nothing. Bare "security"
# is deliberately NOT a keyword: "Senior Security Sales Engineer" is
# a sales role, while "Security Engineer" and "Security Software
# Engineer" are named explicitly.
# Keyword phrases per category, checked in this order (architecture §3).
# The user's 8 categories: specific categories first, Web Development
# before Software Development, Software Development last/general, so
# "Flutter Developer" goes to Mobile, "Data Engineer" to AI & Data,
# "QA Engineer" to QA, "DevOps Engineer" to DevOps, "Security Engineer"
# to Cybersecurity & Networking, "React Developer" / "Django Developer"
# / "Backend Developer" to Web — never to Software just because the
# title says "Developer" or "Engineer". Bare "developer" matches
# nothing. Bare "security" is deliberately NOT a keyword: "Senior
# Security Sales Engineer" is a sales role, while "Security Engineer"
# and "Security Software Engineer" are named explicitly. "Python
# Developer" is Software (Python alone is never Web by itself);
# "Python Django Developer" is Web (the Django phrase wins).
_TITLE_CATEGORY_KEYWORDS: dict[str, tuple[str, ...]] = {
    JobCategory.MOBILE_APP_DEVELOPMENT: (
        "android developer",
        "ios developer",
        "flutter developer",
        "react native developer",
        "mobile app developer",
        "mobile developer",
        "mobile",
        "android",
        "ios",
        "flutter",
        "react native",
        "kotlin",
        "swift",
        "dart",
    ),
    JobCategory.QA_AND_TESTING: (
        "qa engineer",
        "qa intern",
        "qa analyst",
        "qa tester",
        "qa lead",
        "manual tester",
        "automation tester",
        "software tester",
        "quality assurance",
        "test engineer",
        "selenium automation tester",
        "tester",
        "qa",
    ),
    JobCategory.AI_AND_DATA: (
        "ai engineer",
        "machine learning engineer",
        "machine learning",
        "nlp engineer",
        "computer vision engineer",
        "generative ai developer",
        "generative ai",
        "artificial intelligence",
        "deep learning",
        "ml engineer",
        "ai developer",
        "ai trainer",
        "ai enablement",
        "ai integration engineer",
        "research engineer",
        "natural language processing",
        "computer vision",
        "data scientist",
        "data analyst",
        "data engineer",
        "database administrator",
        "database admin",
        "sql developer",
        "data analytics",
        "data science",
        "business intelligence",
        "nlp",
        "ml",
        "ai",
    ),
    JobCategory.DEVOPS_AND_CLOUD: (
        "devops engineer",
        "devops specialist",
        "devops",
        "cloud engineer",
        "site reliability engineer",
        "site reliability",
        "infrastructure engineer",
        # Bare "platform engineer" is deliberately NOT a phrase:
        # "IT Systems Engineer, Client Platform Engineer" is an
        # endpoint-support role (Cybersecurity & Networking), not
        # cloud platform engineering. Only the enterprise-platform
        # form names the DevOps role.
        "enterprise platform engineer",
        "cloud administrator",
        "cloud architect",
        "cloud",
        "sre",
    ),
    JobCategory.CYBERSECURITY_AND_NETWORKING: (
        "penetration tester",
        "penetration testing",
        "security engineer",
        "security software engineer",
        "security analyst",
        "security specialist",
        "soc analyst",
        "soc engineer",
        "cybersecurity",
        "cybersecurity risk",
        "cyber security",
        "cloud security",
        "information security",
        "ethical hacker",
        "ethical hacking",
        "appsec",
        "application security",
        "cyber",
        "network engineer",
        "network administrator",
        "network security",
        "system administrator",
        "systems engineer",
        "service desk",
        "it support",
        "technical support engineer",
        "technical support",
        "it operations",
        "soc",
    ),
    JobCategory.UI_UX_AND_GRAPHIC_DESIGN: (
        "ui designer",
        "ux designer",
        "product designer",
        "web designer",
        "website designer",
        "website design",
        "ui/ux designer",
        "ui/ux",
        "ux researcher",
        "graphic designer",
        "graphics designer",
        "graphic design",
        "figma",
        "ui",
        "ux",
    ),
    JobCategory.WEB_DEVELOPMENT: (
        "frontend developer",
        "front end developer",
        "backend developer",
        "back end developer",
        "full stack developer",
        "full-stack developer",
        "fullstack developer",
        "frontend engineer",
        "backend engineer",
        "full stack engineer",
        "full-stack engineer",
        "web developer",
        "website developer",
        "website engineer",
        "website development",
        "web engineer",
        "react developer",
        "next.js developer",
        "vue developer",
        "angular developer",
        "node.js developer",
        "node developer",
        "php developer",
        "laravel developer",
        "wordpress developer",
        "django developer",
        "python django developer",
        "flask developer",
        "fastapi developer",
        "frontend",
        "backend",
        "full stack",
        "full-stack",
        "web development",
        "react",
        "next.js",
        "vue",
        "angular",
        "node.js",
        "node js",
        "django",
        "flask",
        "fastapi",
        "php",
        "laravel",
        "wordpress",
        "javascript",
        "typescript",
        "html",
        "css",
        "webflow",
    ),
    JobCategory.SOFTWARE_DEVELOPMENT: (
        "software engineer",
        "software developer",
        "software architect",
        "application developer",
        "forward deployed engineer",
        "solutions developer",
        "solution developer",
        "solution architect",
        "solutions architect",
        "implementation engineer",
        "api developer",
        "api engineer",
        "java developer",
        "python developer",
        "spring boot",
        "software development",
        "rest api",
        "python",
        "java",
        "golang",
        "rust",
        "c++",
        "c#",
        "ruby",
        ".net",
        "desktop",
    ),
}

# Tech-stack words, used only in pass 3 of the classifier: the title
# must be a generic tech word ("Developer", "Engineer", "Intern") and
# must not name a non-tech role. These are the raw signals; the
# combination rules in _classify_by_stack decide between them, so
# "Python" alone never lands a generic title in Web Development and
# "Python + TensorFlow" lands in AI & Data, not Web.
_STACK_CATEGORY_KEYWORDS: dict[str, tuple[str, ...]] = {
    JobCategory.MOBILE_APP_DEVELOPMENT: (
        "flutter",
        "react native",
        "mobile app",
        "android",
        "kotlin",
        "swift",
        "dart",
        "xcode",
    ),
    JobCategory.QA_AND_TESTING: (
        "selenium",
        "cypress",
        "playwright",
        "pytest",
        "manual testing",
        "automation testing",
        "quality assurance",
        "test automation",
        "qa testing",
        "software testing",
        "test cases",
        "bug tracking",
    ),
    JobCategory.AI_AND_DATA: (
        "tensorflow",
        "pytorch",
        "machine learning",
        "deep learning",
        "neural network",
        "large language model",
        "generative ai",
        "natural language processing",
        "computer vision",
        "prompt engineering",
        "scikit-learn",
        "pandas",
        "numpy",
        "data science",
        "data analytics",
        "llm",
        "nlp",
    ),
    JobCategory.DEVOPS_AND_CLOUD: (
        "docker",
        "kubernetes",
        "ci/cd",
        "ci-cd",
        "terraform",
        "jenkins",
        "ansible",
        "devops",
        "cloud infrastructure",
        "site reliability",
        "aws",
        "azure",
        "gcp",
        "google cloud",
        "linux",
    ),
    JobCategory.CYBERSECURITY_AND_NETWORKING: (
        "penetration testing",
        "penetration test",
        "vulnerability",
        "firewall",
        "siem",
        "ethical hacking",
        "cyber security",
        "cybersecurity",
        "threat detection",
        "detection and response",
        "security analyst",
        "network security",
        "ccna",
        "tcp/ip",
        "cisco",
        "system administration",
        "it support",
        "technical support",
    ),
    JobCategory.UI_UX_AND_GRAPHIC_DESIGN: (
        "figma",
        "wireframe",
        "wireframing",
        "adobe xd",
        "photoshop",
        "illustrator",
        "prototyping",
        "graphic design",
        "user experience",
        "user interface",
    ),
    JobCategory.WEB_DEVELOPMENT: (
        "django",
        "fastapi",
        "flask",
        "react",
        "angular",
        "vue",
        "next.js",
        "node.js",
        "php",
        "laravel",
        "wordpress",
        "javascript",
        "typescript",
        "graphql",
        "rest api",
        "html",
        "css",
        "frontend",
        "backend",
        "full stack",
        "web development",
    ),
    JobCategory.SOFTWARE_DEVELOPMENT: (
        "python",
        "java",
        "spring boot",
        "golang",
        "rust",
        "ruby",
        ".net",
        "c++",
        "c#",
        "desktop",
        # Legacy enterprise stacks: "RPG/AS400 & JD Edwards
        # EnterpriseOne Developer" is a software developer role, but
        # neither RPG nor AS400 appears in the title phrases.
        "as400",
        "rpg",
    ),
}
_NON_TECH_TITLE_WORDS = (
    "manager",
    "director",
    "account",
    "representative",
    "coordinator",
    "consultant",
    "advisor",
    "specialist",
    "officer",
    "lead",
    "executive",
    "architect",
    "implementation",
    "solutions",
    "solution",
    "demo",
    "assistant",
    "reviewer",
    "designer",
    "writer",
    "copywriter",
    "technician",
    "marketer",
    "physician",
    "doctor",
    "teacher",
    "nurse",
    "lawyer",
)
_NON_TECH_TITLE_PHRASES = (
    "sales engineer",
    "sales executive",
    "sales representative",
    "sales manager",
    "sales specialist",
    "sales operations",
    "sales development",
    "sales ops",
    "marketing manager",
    "marketing specialist",
    "marketing executive",
    "marketing intern",
    "marketing coordinator",
    "digital marketing",
    "content marketing",
)

# Words in a title that mark a generic tech role — the only titles
# that may be classified by their description's stack words (pass 3).
_GENERIC_TECH_TITLE_WORDS = (
    "developer",
    "engineer",
    "programmer",
    "intern",
    "trainee",
    "fresher",
)

# Keywords for the "Other IT Roles" bucket: roles that are IT but fit
# none of the 8 categories (SEO, IT Officer, Content Writer, Digital
# Marketing, Game Developer, Project Manager, Technical Writer, ...).
# These keep a listing counting as IT without forcing it into a
# wrong category.
_OTHER_IT_KEYWORDS = (
    "ui/ux",
    "ux designer",
    "ui designer",
    "graphic designer",
    "graphics designer",
    "qa engineer",
    "quality assurance",
    "tester",
    "software testing",
    "qa testing",
    "devops",
    "ai enablement",
    "cloud engineer",
    "cyber",
    "security analyst",
    "it consultant",
    "it officer",
    "it engineer",
    "seo",
    "technical writer",
    "content writer",
    "digital marketing",
    "salesforce",
    "support engineer",
    "software support",
    "technical support",
    "system administrator",
    "network administrator",
    "network engineer",
    "it support",
    "product designer",
    # Roles found live 2026-12-07 that the classifier skipped as
    # non-IT (all verified from their real descriptions; each stays
    # in Other IT Roles — no specific category fits them):
    "computer operator",
    "it technician",
    "mis officer",
    "functional consultant",
    "erp implementation",
    "chief technology officer",
    "cto",
    "head of technology",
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
    "qa",
    "software tester",
    "tester",
    "testing",
    "support engineer",
    "it support",
    "ai engineer",
    "game",
    "cyber",
    "security",
    "devops",
    "cloud",
    "network",
    "technical writing",
    "documentation",
    "scrum",
    "product manager",
    "business analyst",
    "flutter",
    "android",
    "ios",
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
    """Word-boundary match of a (possibly multi-word) phrase.

    Uses lookarounds instead of ``\\b`` so symbol phrases ("c++",
    "c#", ".net", "node.js") match too — ``\\b`` fails after a
    trailing non-word character.
    """
    return re.search(rf"(?<!\w){re.escape(phrase)}(?!\w)", text) is not None


def _phrases(keywords) -> list[str]:
    return [kw for kw in keywords if " " in kw or "/" in kw]


def _words(keywords) -> list[str]:
    return [kw for kw in keywords if " " not in kw and "/" not in kw]


def _title_pass(title_text: str) -> tuple[str, str] | None:
    """Pass 1: a role phrase/word in the title.

    Returns (category, "phrase" | "word") or None when the title
    names no role. The non-tech guard returns Other IT Roles
    directly: a non-tech title never reaches passes 2 or 3.
    Order: (1a) multi-word phrases of the specific categories,
    (1b) Software's multi-word phrases except the two generic ones,
    (1c) the non-tech guard, (1d) single words of the specific
    categories, (1e) the two generic Software phrases, (1f)
    Software's single words. A specific word beats a generic role
    word in the same title ("Software Engineer - Mobile iOS" is
    Mobile; "Software Engineer, Machine Learning" is AI & Data,
    because the specific phrase wins in 1a).
    """
    specific = {
        cat: kws
        for cat, kws in _TITLE_CATEGORY_KEYWORDS.items()
        if cat != JobCategory.SOFTWARE_DEVELOPMENT
    }
    software_keywords = _TITLE_CATEGORY_KEYWORDS[JobCategory.SOFTWARE_DEVELOPMENT]
    generic_software_phrases = ("software engineer", "software developer")
    for category, keywords in specific.items():
        if any(_contains(title_text, kw) for kw in _phrases(keywords)):
            return category, "phrase"
    for phrase in _phrases(software_keywords):
        if phrase not in generic_software_phrases and _contains(
            title_text, phrase
        ):
            return JobCategory.SOFTWARE_DEVELOPMENT, "phrase"
    if any(
        _contains(title_text, word)
        for word in (*_NON_TECH_TITLE_WORDS, *_NON_TECH_TITLE_PHRASES)
    ):
        return JobCategory.OTHER_IT_ROLES, "guard"
    for category, keywords in specific.items():
        if any(_contains(title_text, kw) for kw in _words(keywords)):
            return category, "word"
    for phrase in generic_software_phrases:
        if _contains(title_text, phrase):
            return JobCategory.SOFTWARE_DEVELOPMENT, "phrase"
    if any(_contains(title_text, kw) for kw in _words(software_keywords)):
        return JobCategory.SOFTWARE_DEVELOPMENT, "word"
    return None


def _description_pass(head_text: str) -> str | None:
    """Pass 2: the same role phrases restated in the first 300
    characters of the description ("We are hiring a DevOps
    Engineer..."). Only multi-word phrases: a single word in a
    description is a passing mention, not a role."""
    for category, keywords in _TITLE_CATEGORY_KEYWORDS.items():
        if any(_contains(head_text, kw) for kw in _phrases(keywords)):
            return category
    return None


# Sentences that mention a technology only as a preferred / nice-to-
# have skill. Stripped from the pass-3 text, so a preferred skill
# never decides the category.
_PREFERRED_SKILL_RE = re.compile(
    r"[^.!?]*\b(nice to have|a plus|preferred|good to have|desirable"
    r"|bonus|familiarity with|exposure to|knowledge of)\b[^.!?]*[.!?]",
    re.IGNORECASE,
)


def _strip_preferred(text: str) -> str:
    return _PREFERRED_SKILL_RE.sub(" ", text or "")


def _techs_present(text: str, skills: list[str] | None) -> set[str]:
    """Tech tokens present in the core text.

    ``required_skills`` corroborates but never decides on its own:
    a skill that appears only in the skills list (e.g. a preferred
    skill the extractor picked up) is ignored — a tech counts only
    when it also appears in the title/description/responsibilities
    text. The parameter is kept so callers pass the full listing
    through one classification service.
    """
    lowered = (text or "").lower()
    found = set()
    for keywords in _STACK_CATEGORY_KEYWORDS.values():
        for kw in keywords:
            if _contains(lowered, kw):
                found.add(kw)
    return found


def _classify_by_stack(techs: set[str], near_text: str) -> str | None:
    """Pass 3: tech-combination rules over a generic title's text.

    Priority: Mobile, QA, AI & Data, DevOps & Cloud, Cybersecurity &
    Networking, UI/UX & Graphic Design, Web, Software. Combinations:
    Python+Django/Flask/FastAPI -> Web; Python+TensorFlow/PyTorch/
    Pandas/NumPy/scikit-learn -> AI & Data; Python+Selenium/PyTest
    -> QA; Python alone -> Software, never Web.
    """
    has = lambda *words: any(w in techs for w in words)
    text = near_text.lower()
    if has("flutter", "react native", "mobile app", "android", "kotlin",
           "swift", "dart", "xcode"):
        return JobCategory.MOBILE_APP_DEVELOPMENT
    if has("selenium", "cypress", "playwright", "pytest",
           "manual testing", "automation testing", "quality assurance",
           "test automation", "qa testing", "software testing",
           "test cases", "bug tracking"):
        return JobCategory.QA_AND_TESTING
    if (
        has("tensorflow", "pytorch", "scikit-learn")
        or ("python" in techs and has("pandas", "numpy"))
        or has("machine learning", "deep learning", "neural network",
              "large language model", "generative ai",
              "natural language processing", "computer vision",
              "prompt engineering", "data science", "data analytics",
              "llm", "nlp")
    ):
        return JobCategory.AI_AND_DATA
    if has("docker", "kubernetes", "ci/cd", "ci-cd", "terraform",
           "jenkins", "ansible", "devops", "cloud infrastructure",
           "site reliability", "aws", "azure", "gcp", "google cloud",
           "linux"):
        return JobCategory.DEVOPS_AND_CLOUD
    if has("penetration testing", "penetration test", "vulnerability",
           "firewall", "siem", "ethical hacking", "cyber security",
           "cybersecurity", "threat detection",
           "detection and response", "security analyst",
           "network security", "ccna", "tcp/ip", "cisco",
           "system administration", "it support", "technical support"):
        return JobCategory.CYBERSECURITY_AND_NETWORKING
    if has("figma", "wireframe", "wireframing", "adobe xd", "photoshop",
           "illustrator", "prototyping", "graphic design",
           "user experience", "user interface"):
        return JobCategory.UI_UX_AND_GRAPHIC_DESIGN
    if (
        ("python" in techs and has("django", "fastapi", "flask"))
        or has("django", "fastapi", "flask", "react", "angular", "vue",
              "next.js", "node.js", "php", "laravel", "wordpress",
              "javascript", "typescript", "graphql", "rest api", "html",
              "css", "frontend", "backend", "full stack",
              "web development")
    ):
        return JobCategory.WEB_DEVELOPMENT
    if has("python", "java", "spring boot", "golang", "rust", "ruby",
           ".net", "c++", "c#", "desktop", "as400", "rpg"):
        return JobCategory.SOFTWARE_DEVELOPMENT
    return None


def _corroborated(category: str, text: str) -> bool:
    """True when the responsibilities/description text mentions the
    matched category's own tech or role words."""
    lowered = (text or "").lower()
    keywords = (
        _TITLE_CATEGORY_KEYWORDS.get(category, ())
        + _STACK_CATEGORY_KEYWORDS.get(category, ())
    )
    return any(_contains(lowered, kw) for kw in keywords)


def classify_with_confidence(
    title: str,
    description: str = "",
    required_skills: list[str] | None = None,
    responsibilities: str = "",
) -> tuple[str, str]:
    """(category, confidence) from title + description + required
    skills + responsibilities.

    Three passes (see module docstring): (1) role phrase in the
    title, specific categories first, Software last; (2) the same
    role phrases in the first 300 characters of the description;
    (3) tech-combination rules in the first 1,500 characters, only
    for a generic tech title. A titled role is never overridden by
    a description mention ("Software Engineer" + "machine learning"
    in the description stays Software; "Software Engineer, Machine
    Learning" in the title is AI & Data). Nothing matches ->
    Other IT Roles.

    Confidence: high = clear title role phrase + matching
    responsibilities/description; medium = generic title but
    relevant tech/responsibilities, a clear title with no
    corroborating text, or a title phrase contradicted by nothing
    but unmatched in the text; low = insufficient or conflicting
    info (including every Other IT Roles result).
    """
    title_text = (title or "").lower()
    body = f"{description or ''} {responsibilities or ''}"
    # Pass 1 — the title decides.
    title_match = _title_pass(title_text)
    if title_match is not None:
        category, kind = title_match
        if kind == "guard":
            return JobCategory.OTHER_IT_ROLES, ClassificationConfidence.LOW
        if kind == "word":
            return category, ClassificationConfidence.MEDIUM
        # A phrase in the title: high only when the body backs it
        # up; low when the body's opening restates a *different*
        # specific role (conflicting info) — the title still wins,
        # per the primary-function rule, but not confidently.
        head = f"{title or ''} {(description or '')[:300]}".lower()
        other_role = _description_pass(head)
        if other_role is not None and other_role != category:
            return category, ClassificationConfidence.LOW
        if body.strip() and _corroborated(category, body):
            return category, ClassificationConfidence.HIGH
        return category, ClassificationConfidence.MEDIUM
    # Pass 2 — role restated at the top of the description.
    head = f"{title or ''} {(description or '')[:300]}".lower()
    category = _description_pass(head)
    if category is not None:
        return category, ClassificationConfidence.MEDIUM
    if not any(_contains(title_text, word) for word in _GENERIC_TECH_TITLE_WORDS):
        return JobCategory.OTHER_IT_ROLES, ClassificationConfidence.LOW
    # Pass 3 — tech combinations in the first 1,500 characters,
    # preferred-skill mentions stripped out.
    near_text = _strip_preferred(
        f"{title or ''} {(description or '')[:1500]} "
        f"{(responsibilities or '')[:1500]}"
    )
    techs = _techs_present(near_text, required_skills)
    category = _classify_by_stack(techs, near_text)
    if category is not None:
        return category, ClassificationConfidence.MEDIUM
    return JobCategory.OTHER_IT_ROLES, ClassificationConfidence.LOW


def classify_category(
    title: str,
    description: str = "",
    required_skills: list[str] | None = None,
    responsibilities: str = "",
) -> str:
    """Category only; see ``classify_with_confidence`` for the rules."""
    category, _confidence = classify_with_confidence(
        title, description, required_skills, responsibilities
    )
    return category


def is_it_job(
    title: str,
    description: str = "",
    source_categories: list[str] | None = None,
    skills: list[str] | None = None,
) -> bool:
    """True when a listing is an IT role at all.

    A listing counts as IT when its category is one of the eight tech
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
    """On-site / Hybrid / Remote / Unknown from location + description.

    Explicit signals only, checked in this order: Hybrid first (an
    office-days pattern beats a bare "remote" in the location), then
    Remote from the location field, then On-site, then Remote from
    the description's explicit phrases. "Online interview", "online
    application", "apply online" and "company has an online
    presence" are NOT remote signals — they are stripped before
    matching, and no remote phrase below contains "online". Nothing
    determines it -> "Unknown", never guessed.
    """
    location = (location_text or "").lower()
    description = _strip_online_process_text(description or "")
    text = f"{location} {description}".lower()
    if any(_contains(text, phrase) for phrase in _HYBRID_PHRASES):
        return WorkArrangement.HYBRID
    if _contains(location, "remote") or _contains(location, "anywhere"):
        return WorkArrangement.REMOTE
    if any(_contains(text, phrase) for phrase in _ON_SITE_PHRASES):
        return WorkArrangement.ON_SITE
    if any(_contains(text, phrase) for phrase in _REMOTE_PHRASES):
        return WorkArrangement.REMOTE
    return WorkArrangement.UNKNOWN


# Phrases that mark a hybrid arrangement: office attendance on some
# days, the rest remote.
_HYBRID_PHRASES = (
    "hybrid",
    "days in office",
    "day in office",
    "days a week in office",
    "day a week in office",
    "flexible office and home",
    "office and home",
    "partly remote",
    "partially remote",
    "some days remote",
    "split between office and home",
    "mix of office and remote",
    "days in the office",
)

# Explicit remote phrases (description text). Bare "remote" is NOT
# in this list: in a description it is usually a passing mention
# ("remote team", "remote interview"). The location field's "remote"
# is handled separately above.
_REMOTE_PHRASES = (
    "work from home",
    "fully remote",
    "remote work",
    "remote-first",
    "remote first",
    "remote job",
    "remote position",
    "work remotely",
    "100% remote",
    "remote eligible",
    "remote worldwide",
    "remote - worldwide",
)

_ON_SITE_PHRASES = (
    "office-based",
    "office based",
    "must attend office",
    "on-site",
    "onsite",
    "in-office",
    "in office",
    "work from office",
    "work in office",
    "based in our office",
    "based at our office",
    "office-based role",
)

# "Online ..." process phrases: an online interview / application is
# about how to apply, not where the work happens. Stripped before
# work-arrangement matching so they can never count as remote.
_ONLINE_PROCESS_RE = re.compile(
    r"[^.!?]*\b(online interview|online application|apply online"
    r"|online presence|apply through our website|interview.*online"
    r"|online assessment)\b[^.!?]*[.!?]",
    re.IGNORECASE,
)


def _strip_online_process_text(text: str) -> str:
    return _ONLINE_PROCESS_RE.sub(" ", text or "")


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
    """Map a location to its parent Nepal city for the filter.

    Lalitpur and Bhaktapur are their own cities (the earlier merge
    into Kathmandu was reversed by the user-approved 8-category
    switch). Small areas map to their parent city (New Baneshwor /
    Koteshwor / Putalisadak -> Kathmandu, Pulchowk / Jawalakhel ->
    Lalitpur, Suryabinayak -> Bhaktapur, Milanchowk -> Butwal,
    Lakeside -> Pokhara). A location that only says "remote" /
    "anywhere" / "worldwide" is "Remote" — remote jobs are never
    Kathmandu. Missing, country-only ("Nepal"), or unclear / non-
    Nepal text ("Toronto", "Europe") -> "Unknown". The original
    text is kept separately on the job (``original_location``) and
    shown on the job details page; this function returns only the
    filter value. Never use a company HQ as the job location.
    """
    text = (location or "").strip()
    if not text:
        return "Unknown"
    lowered = text.lower()
    for city in NEPAL_CITIES:
        if _contains(lowered, city.lower()):
            return city
    for area, city in _AREA_TO_CITY.items():
        if _contains(lowered, area):
            return city
    if any(_contains(lowered, word) for word in ("remote", "anywhere", "worldwide")):
        return "Remote"
    return "Unknown"


# Small areas -> parent city. Only areas verified against the actual
# location strings in the database (Bishalnagar, Budhanilkantha,
# Mid Baneshwor / Lakhe Chaur Marg) plus common, unambiguous Nepali
# neighbourhoods. Kupondole / Sanepa / Jhamsikhel are Lalitpur, not
# Kathmandu; Patan is Lalitpur's old name.
_AREA_TO_CITY: dict[str, str] = {
    # Kathmandu
    "new baneshwor": "Kathmandu",
    "baneshwor": "Kathmandu",
    "koteshwor": "Kathmandu",
    "putalisadak": "Kathmandu",
    "bishalnagar": "Kathmandu",
    "budhanilkantha": "Kathmandu",
    "mid baneshwor": "Kathmandu",
    "lakhe chaur marg": "Kathmandu",
    "thamel": "Kathmandu",
    "lazimpat": "Kathmandu",
    "baluwatar": "Kathmandu",
    "maharajgunj": "Kathmandu",
    "chabahil": "Kathmandu",
    "kalanki": "Kathmandu",
    "kirtipur": "Kathmandu",
    "jorpati": "Kathmandu",
    "dillibazar": "Kathmandu",
    "anamnagar": "Kathmandu",
    "tripureshwor": "Kathmandu",
    "kalimati": "Kathmandu",
    "teku": "Kathmandu",
    "gyaneshwor": "Kathmandu",
    "maitidevi": "Kathmandu",
    "sinamangal": "Kathmandu",
    "gairidhara": "Kathmandu",
    "naxal": "Kathmandu",
    "hattisar": "Kathmandu",
    "durbarmarg": "Kathmandu",
    "boudha": "Kathmandu",
    "swoyambhu": "Kathmandu",
    "thankot": "Kathmandu",
    # Lalitpur
    "pulchowk": "Lalitpur",
    "jawalakhel": "Lalitpur",
    "patan": "Lalitpur",
    "kupondole": "Lalitpur",
    "sanepa": "Lalitpur",
    "lagankhel": "Lalitpur",
    "mangalbazar": "Lalitpur",
    "jhamsikhel": "Lalitpur",
    "dhobighat": "Lalitpur",
    "satdobato": "Lalitpur",
    "gwarko": "Lalitpur",
    "imadol": "Lalitpur",
    "harisiddhi": "Lalitpur",
    "lubhu": "Lalitpur",
    "nakhipot": "Lalitpur",
    "ekantakuna": "Lalitpur",
    # Bhaktapur
    "suryabinayak": "Bhaktapur",
    "thimi": "Bhaktapur",
    "madhyapur thimi": "Bhaktapur",
    "changunarayan": "Bhaktapur",
    "nagarkot": "Bhaktapur",
    # Pokhara
    "lakeside": "Pokhara",
    "bagar": "Pokhara",
    "chipledhunga": "Pokhara",
    "mahendrapul": "Pokhara",
    # Butwal
    "milanchowk": "Butwal",
    "milan chowk": "Butwal",
    "tilottama": "Butwal",
    "sainamaina": "Butwal",
    # Chitwan
    "bharatpur": "Chitwan",
    "narayangadh": "Chitwan",
    "narayanghat": "Chitwan",
}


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
