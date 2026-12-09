"""Tests for the SathiJob scraper.

Fixtures are trimmed from live fetches (2026-12-07): the sitemap
keeps 2 category pages, 3 IT detail pages (one duplicated) and 2
non-IT detail pages, with the live uniform lastmod kept as-is; the
detail sample keeps only the parts the scraper reads from the real
AI Engineer page, with its dates moved forward so the listing is
live in tests. Network is always mocked — no live site is hit by any
test here.
"""

import json
from datetime import date
from pathlib import Path
from unittest.mock import Mock

from django.test import TestCase

from jobs.models import Job, ScraperLog, Source
from scrapers import source_registry
from scrapers.sources.sathijob import SathiJobScraper

FIXTURES = Path(__file__).resolve().parent / "fixtures"


def _load_text(name):
    return (FIXTURES / name).read_text(encoding="utf-8")


def _source(name="SathiJob", permission="Public access permitted", enabled=True, **overrides):
    data = {
        "source_name": name,
        "base_url": "https://sathijob.com/",
        "source_type": "public_page",
        "collection_method": "test",
        "permission_status": permission,
        "is_enabled": enabled,
    }
    data.update(overrides)
    return Source.objects.create(**data)


def _sathijob_ld(
    title,
    company,
    deadline="2027-01-15",
    posted="2026-12-01",
    description=None,
    employment="FULL_TIME",
    location="Kathmandu",
):
    """Minimal detail page with a JobPosting JSON-LD block."""
    if description is None:
        description = f"<p>{title} role. Build and maintain software systems.</p>"
    ld = {
        "@context": "http://schema.org/",
        "@type": "JobPosting",
        "title": title,
        "description": description,
        "datePosted": posted,
        "validThrough": deadline,
        "employmentType": employment,
        "hiringOrganization": {"@type": "Organization", "name": company},
        "jobLocation": {
            "@type": "Place",
            "address": {
                "@type": "PostalAddress",
                "addressCountry": "NP",
                "addressLocality": location,
            },
        },
    }
    return (
        "<html><head>"
        f"<title>{title} at {company} in {location} | SathiJob</title>"
        '<script type="application/ld+json">'
        + json.dumps(ld)
        + "</script></head><body>"
        f"<h1>{title}</h1>"
        "</body></html>"
    )


class SathiJobTests(TestCase):
    def _scraper(self):
        return SathiJobScraper(_source())

    def test_detail_entries_only_detail_pages_in_sitemap_order(self):
        scraper = self._scraper()
        entries = scraper._detail_entries(_load_text("sathijob_sitemap_sample.xml"))
        # 6 detail entries (one IT slug twice); the 2 category pages
        # (/jobs/it, /jobs/seo) are excluded without being fetched.
        self.assertEqual(len(entries), 6)
        self.assertEqual(
            [url.rstrip("/").rsplit("/", 1)[-1] for url in entries],
            [
                "sales-officer-1335-midlevel-fulltime-onsite-1",
                "marketing-lead-1334-seniorlevel-fulltime-onsite",
                "ai-engineer-local-seo-and-backlinking-midlevel-fulltime-remote",
                "senior-backend-developer-laravel-and-ai-id-1309-seniorlevel-fulltime-onsite",
                "junior-full-stack-developer-id-1142-copy-juniorlevel-fulltime-remote-1",
                "junior-full-stack-developer-id-1142-copy-juniorlevel-fulltime-remote-1",
            ],
        )
        # The live sitemap gives every entry the same lastmod, so
        # order comes from the sitemap itself, not from lastmod.
        self.assertTrue(all("/jobs/" in url for url in entries))

    def test_looks_it(self):
        scraper = self._scraper()
        # The bare "ai" token catches roles the phrase check misses.
        self.assertTrue(
            scraper._looks_it(
                "https://sathijob.com/jobs/ai-engineer-local-seo-and-backlinking-midlevel-fulltime-remote"
            )
        )
        self.assertTrue(
            scraper._looks_it(
                "https://sathijob.com/jobs/senior-backend-developer-laravel-and-ai-id-1309-seniorlevel-fulltime-onsite"
            )
        )
        self.assertFalse(
            scraper._looks_it(
                "https://sathijob.com/jobs/sales-officer-1335-midlevel-fulltime-onsite-1"
            )
        )
        self.assertFalse(
            scraper._looks_it(
                "https://sathijob.com/jobs/marketing-lead-1334-seniorlevel-fulltime-onsite"
            )
        )

    def test_fetch_detail_json_ld(self):
        scraper = self._scraper()
        scraper._get_text = lambda url, params=None, accept="text/html": (
            _load_text("sathijob_detail_sample.html")
        )
        detail = scraper._fetch_detail(
            "https://sathijob.com/jobs/ai-engineer-local-seo-and-backlinking-midlevel-fulltime-remote",
            "ai-engineer-local-seo-and-backlinking-midlevel-fulltime-remote",
        )
        # The "(ID 1323)" suffix is stripped from the stored title.
        self.assertEqual(detail["title"], "AI Engineer – Local SEO & Backlinking")
        self.assertEqual(detail["company_name"], "Talentsathi")
        self.assertEqual(detail["location"], "Kathmandu")
        self.assertEqual(detail["posted_date"], date(2026, 12, 6))
        self.assertEqual(detail["deadline"], date(2027, 1, 31))
        self.assertEqual(detail["employment_type"], "full-time")
        # Description is plain text: no &nbsp; or &#39; entities left.
        self.assertNotIn("&nbsp;", detail["description"])
        self.assertNotIn("&#39;", detail["description"])
        self.assertIn("Australian AI platform", detail["description"])

    def test_clean_title_strips_every_live_id_suffix(self):
        from scrapers.sources.sathijob import _clean_title

        cases = [
            ("AI Engineer – Local SEO & Backlinking (ID 1323)", "", "AI Engineer – Local SEO & Backlinking"),
            ("Senior Backend Developer-Laravel & AI ID-1309", "", "Senior Backend Developer-Laravel & AI"),
            ("Senior Graphic Designer ID 1247", "", "Senior Graphic Designer"),
            ("Frontend Developer / QA Engineer ID- 1280", "", "Frontend Developer / QA Engineer"),
            ("Local SEO Specialist ID-1043 ", "", "Local SEO Specialist"),
            (
                "Digital Marketing Associate 1332",
                "digital-marketing-associate-1332-juniorlevel-fulltime-onsite",
                "Digital Marketing Associate",
            ),
            (
                "Graphics designer 1331",
                "graphics-designer-1331-entrylevel-fulltime-onsite",
                "Graphics designer",
            ),
        ]
        for raw, slug, expected in cases:
            self.assertEqual(_clean_title(raw, slug), expected)
        # A bare trailing number NOT in the slug is a real title
        # word, not a job id — it is kept.
        self.assertEqual(
            _clean_title(
                "Graduate Trainee 2025",
                "graduate-trainee-midlevel-fulltime-onsite",
            ),
            "Graduate Trainee 2025",
        )

    def test_fetch_detail_falls_back_to_page_without_json_ld(self):
        scraper = self._scraper()
        html = (
            "<html><head><title>AI Engineer – Local SEO &amp; Backlinking "
            "(ID 1323) at Talentsathi in Kathmandu | SathiJob</title></head>"
            "<body><p>Build the AI agent's local SEO capability.</p></body></html>"
        )
        scraper._get_text = lambda url, params=None, accept="text/html": html
        detail = scraper._fetch_detail(
            "https://sathijob.com/jobs/ai-engineer-local-seo-and-backlinking-midlevel-fulltime-remote",
            "ai-engineer-local-seo-and-backlinking-midlevel-fulltime-remote",
        )
        self.assertEqual(detail["title"], "AI Engineer – Local SEO & Backlinking")
        self.assertEqual(detail["company_name"], "Talentsathi")
        self.assertEqual(detail["location"], "Kathmandu")
        self.assertIsNone(detail["posted_date"])
        self.assertIsNone(detail["deadline"])

    def test_expired_listings_are_skipped(self):
        scraper = self._scraper()
        self.assertFalse(
            scraper._is_wanted(
                {
                    "title": "AI Engineer",
                    "description": "Build AI systems and agents.",
                    "deadline": date(2026, 11, 27),
                }
            )
        )
        self.assertTrue(
            scraper._is_wanted(
                {
                    "title": "AI Engineer",
                    "description": "Build AI systems and agents.",
                    "deadline": date(2027, 1, 15),
                }
            )
        )
        # A non-IT role is skipped even with a live deadline.
        self.assertFalse(
            scraper._is_wanted(
                {
                    "title": "Sales Officer",
                    "description": "Sell products and meet targets.",
                    "deadline": date(2027, 1, 15),
                }
            )
        )
        # A multi-role bundle with a near-empty description is
        # skipped even though its title contains "Program Manager".
        self.assertFalse(
            scraper._is_wanted(
                {
                    "title": (
                        "Auxiliary Nurse Midwife (ANM), Anesthesia "
                        "Assistant, Program Manager, Staff Nurse, "
                        "Radiographer"
                    ),
                    "description": "Tagged as: Bajura",
                    "deadline": date(2027, 1, 15),
                }
            )
        )

    def test_parse_job_and_normalization(self):
        scraper = self._scraper()
        raw = {
            "title": "AI Engineer – Local SEO & Backlinking",
            "company_name": "Talentsathi",
            "description": (
                "You will join the engineering team to build the AI "
                "agent's local SEO and backlinking capability."
            ),
            "location": "Kathmandu",
            "posted_date": date(2026, 12, 6),
            "deadline": date(2027, 1, 31),
            "employment_type": "full-time",
            "original_job_url": "https://sathijob.com/jobs/ai-engineer-local-seo-and-backlinking-midlevel-fulltime-remote",
            "source_job_id": "ai-engineer-local-seo-and-backlinking-midlevel-fulltime-remote",
        }
        normalized = scraper.normalize_job(scraper.parse_job(raw))
        self.assertEqual(normalized["job_category"], "AI & Data")
        self.assertEqual(normalized["job_type"], "full-time")
        self.assertIsNone(normalized["salary_min"])
        self.assertEqual(
            normalized["application_url"],
            "https://sathijob.com/jobs/ai-engineer-local-seo-and-backlinking-midlevel-fulltime-remote",
        )

    def _collect_scraper(self, source=None):
        source = source or _source()
        scraper = SathiJobScraper(source)
        scraper.request_delay = 0
        requested = []

        def _get_text(url, params=None, accept="text/html"):
            requested.append(url)
            if url == "https://sathijob.com/sitemap.xml":
                return _load_text("sathijob_sitemap_sample.xml")
            if "ai-engineer-local-seo-and-backlinking" in url:
                return _load_text("sathijob_detail_sample.html")
            if "senior-backend-developer-laravel-and-ai" in url:
                return _sathijob_ld(
                    "Senior Backend Developer – Laravel and AI (ID 1309)",
                    "Talentsathi",
                    description="<p>Build Laravel backend APIs and AI features.</p>",
                )
            if "junior-full-stack-developer" in url:
                return _sathijob_ld(
                    "Junior Full Stack Developer (ID 1142)",
                    "Talentsathi",
                    description="<p>Build full stack web applications.</p>",
                )
            return "<html><body><p>Some other page.</p></body></html>"

        scraper._get_text = _get_text
        return scraper, requested

    def test_collect_adds_it_jobs_and_second_run_adds_nothing(self):
        scraper, requested = self._collect_scraper()
        result = scraper.collect()
        self.assertEqual(result["status"], "success")
        # 6 sitemap entries, but only the 3 IT-looking slugs are
        # fetched; all 3 are IT, so all 3 are added.
        self.assertEqual(result["jobs_added"], 3)
        self.assertEqual(Job.objects.filter(source_name="SathiJob").count(), 3)
        self.assertEqual(
            set(
                Job.objects.filter(source_name="SathiJob").values_list(
                    "title", flat=True
                )
            ),
            {
                "AI Engineer – Local SEO & Backlinking",
                "Senior Backend Developer – Laravel and AI",
                "Junior Full Stack Developer",
            },
        )
        self.assertEqual(
            Job.objects.get(
                title="AI Engineer – Local SEO & Backlinking"
            ).company_name,
            "Talentsathi",
        )
        self.assertEqual(
            Job.objects.get(
                title="AI Engineer – Local SEO & Backlinking"
            ).job_category,
            "AI & Data",
        )
        self.assertEqual(
            Job.objects.get(
                title="Senior Backend Developer – Laravel and AI"
            ).job_category,
            "Web Development",
        )
        # Non-IT slugs were never fetched at all.
        self.assertNotIn(
            "https://sathijob.com/jobs/sales-officer-1335-midlevel-fulltime-onsite-1",
            requested,
        )
        self.assertNotIn(
            "https://sathijob.com/jobs/marketing-lead-1334-seniorlevel-fulltime-onsite",
            requested,
        )
        # Category pages were never fetched either.
        self.assertNotIn("https://sathijob.com/jobs/it", requested)
        self.assertNotIn("https://sathijob.com/jobs/seo", requested)
        # The duplicated Junior Full Stack slug was fetched only once.
        self.assertEqual(
            requested.count(
                "https://sathijob.com/jobs/junior-full-stack-developer-id-1142-copy-juniorlevel-fulltime-remote-1"
            ),
            1,
        )
        # Second run: all collected slugs are already known, so
        # their detail pages are not fetched again.
        fetched_before = len(requested)
        result = scraper.collect()
        new_requests = requested[fetched_before:]
        self.assertEqual(result["jobs_added"], 0)
        self.assertEqual(result["jobs_found"], 0)
        self.assertNotIn(
            "https://sathijob.com/jobs/ai-engineer-local-seo-and-backlinking-midlevel-fulltime-remote",
            new_requests,
        )
        self.assertNotIn(
            "https://sathijob.com/jobs/senior-backend-developer-laravel-and-ai-id-1309-seniorlevel-fulltime-onsite",
            new_requests,
        )
        self.assertEqual(Job.objects.filter(source_name="SathiJob").count(), 3)

    def test_collect_skips_known_slugs_without_fetching(self):
        source = _source()
        Job.objects.create(
            title="AI Engineer – Local SEO & Backlinking",
            company_name="Talentsathi",
            normalized_title="ai engineer – local seo & backlinking",
            job_category="AI & Data",
            source_name="SathiJob",
            source_job_id="ai-engineer-local-seo-and-backlinking-midlevel-fulltime-remote",
            original_job_url="https://sathijob.com/jobs/ai-engineer-local-seo-and-backlinking-midlevel-fulltime-remote",
        )
        scraper, requested = self._collect_scraper(source)
        result = scraper.collect()
        self.assertEqual(result["status"], "success")
        self.assertEqual(result["jobs_added"], 2)
        self.assertNotIn(
            "https://sathijob.com/jobs/ai-engineer-local-seo-and-backlinking-midlevel-fulltime-remote",
            requested,
        )
        self.assertEqual(Job.objects.filter(source_name="SathiJob").count(), 3)

    def test_invalid_listing_is_skipped_not_fatal(self):
        source = _source()
        scraper = SathiJobScraper(source)

        def _get_text(url, params=None, accept="text/html"):
            if url == "https://sathijob.com/sitemap.xml":
                return _load_text("sathijob_sitemap_sample.xml")
            if "ai-engineer-local-seo-and-backlinking" in url:
                # No company: invalid, must be skipped, not fatal.
                return _sathijob_ld(
                    "AI Engineer – Local SEO & Backlinking (ID 1323)", ""
                )
            if "senior-backend-developer-laravel-and-ai" in url:
                return _sathijob_ld(
                    "Senior Backend Developer – Laravel and AI (ID 1309)",
                    "Talentsathi",
                    description="<p>Build Laravel backend APIs and AI features.</p>",
                )
            if "junior-full-stack-developer" in url:
                return _sathijob_ld(
                    "Junior Full Stack Developer (ID 1142)",
                    "Talentsathi",
                    description="<p>Build full stack web applications.</p>",
                )
            return "<html><body><p>Some other page.</p></body></html>"

        scraper._get_text = _get_text
        result = scraper.collect()
        self.assertEqual(result["status"], "partial")
        self.assertEqual(result["jobs_added"], 2)
        self.assertEqual(result["errors"], 1)
        self.assertEqual(Job.objects.filter(source_name="SathiJob").count(), 2)

    def test_403_blocks_and_disables_source(self):
        source = _source()
        scraper = SathiJobScraper(source)
        scraper.request_delay = 0
        response = Mock()
        response.status_code = 403
        response.headers = {}
        scraper.session = Mock()
        scraper.session.get.return_value = response
        result = scraper.collect()
        self.assertEqual(result["status"], "blocked")
        source.refresh_from_db()
        self.assertFalse(source.is_enabled)
        self.assertIn("403", source.last_error)
        log = ScraperLog.objects.get(source=source)
        self.assertEqual(log.status, "blocked")

    def test_registry_returns_sathijob_for_public_source(self):
        source = _source(permission="Public access permitted")
        scraper = source_registry.get_scraper(source)
        self.assertIsInstance(scraper, SathiJobScraper)
        self.assertEqual(scraper.permission_status, "Public access permitted")
