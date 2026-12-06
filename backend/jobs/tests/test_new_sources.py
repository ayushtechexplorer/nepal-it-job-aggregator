"""Tests for the new source scrapers (audit 2026-12-06).

Fixtures are real listings trimmed from live fetches, except the
Remotive sample, which follows the API shape documented in
docs/source-inventory.md (the Remotive API 403s the page fetcher;
the live collect run is the real validation there). Network is
always mocked — no live site is hit by any test here.
"""

import json
from datetime import date
from pathlib import Path

import feedparser
from django.core.management import call_command
from django.test import TestCase

from jobs.models import Job, Source
from scrapers import normalizer
from scrapers import source_registry
from scrapers.base_scraper import SourceDisabled, SourceNotCollectable
from scrapers.sources.internsathi import InternSathiScraper, _is_detail_url
from scrapers.sources.jobicy import JobicyScraper, _is_nepal_eligible as jobicy_eligible
from scrapers.sources.jobsnepal import JobsNepalScraper
from scrapers.sources.remoteok import RemoteOKScraper
from scrapers.sources.remotive import (
    RemotiveScraper,
    _is_nepal_eligible as remotive_eligible,
    _parse_salary_text,
)
from scrapers.sources.weworkremotely import WeWorkRemotelyScraper
from scrapers.sources.workingnomads import (
    WorkingNomadsScraper,
    _is_nepal_eligible as nomads_eligible,
)

FIXTURES = Path(__file__).resolve().parent / "fixtures"


def _load_json(name):
    with open(FIXTURES / name, encoding="utf-8") as handle:
        return json.load(handle)


def _load_text(name):
    return (FIXTURES / name).read_text(encoding="utf-8")


def _source(name, permission="Authorized", enabled=True, **overrides):
    data = {
        "source_name": name,
        "base_url": "https://example.com/",
        "source_type": "official_api",
        "collection_method": "test",
        "permission_status": permission,
        "is_enabled": enabled,
    }
    data.update(overrides)
    return Source.objects.create(**data)


# ---------------------------------------------------------------------------
# Normalizer additions
# ---------------------------------------------------------------------------


class RegionRestrictionTests(TestCase):
    def test_explicit_restrictions(self):
        self.assertTrue(
            normalizer.has_region_restriction(
                "Candidates must be authorized to work in the United States"
            )
        )
        self.assertTrue(normalizer.has_region_restriction("Ubicación: LATAM"))
        self.assertTrue(normalizer.has_region_restriction("Europe only"))
        self.assertTrue(
            normalizer.has_region_restriction("This role is USA only")
        )

    def test_no_restriction(self):
        self.assertFalse(normalizer.has_region_restriction("work from anywhere"))
        self.assertFalse(normalizer.has_region_restriction("Remote — Worldwide"))
        self.assertFalse(normalizer.has_region_restriction(""))
        # Word-boundary trap: "focus only" must NOT trigger "us only".
        self.assertFalse(normalizer.has_region_restriction("focus only"))

    def test_development_category_counts_as_it(self):
        self.assertTrue(
            normalizer.is_it_job("Something", "", source_categories=["Development"])
        )

    def test_plain_text_strips_html(self):
        self.assertEqual(
            normalizer.plain_text("<p>Python and <strong>Django</strong> work.</p>"),
            "Python and Django work.",
        )

    def test_parse_date_with_comma(self):
        self.assertEqual(normalizer.parse_date("02 Nov, 2026"), date(2026, 11, 2))

    def test_bare_testing_is_not_it_but_software_testing_is(self):
        # "Testing and Commissioning" (civil works) must not pass as IT,
        # but a real software-testing role still must.
        self.assertFalse(
            normalizer.is_it_job(
                "Call for Bid for Testing and Commissioning of Solar Power "
                "Lamp Posts",
                "",
            )
        )
        self.assertTrue(
            normalizer.is_it_job("Software Testing Engineer", "")
        )
        self.assertTrue(normalizer.is_it_job("QA Testing Lead", ""))


# ---------------------------------------------------------------------------
# Remote OK
# ---------------------------------------------------------------------------


class RemoteOKTests(TestCase):
    def test_parse_job(self):
        scraper = RemoteOKScraper(_source("Remote OK"))
        data = scraper.parse_job(_load_json("remoteok_sample.json")[0])
        self.assertEqual(data["title"], "Principal Software Engineer")
        self.assertEqual(data["company_name"], "Vytalize Health")
        self.assertEqual(data["source_job_id"], "1137508")
        self.assertIsNone(data["salary_min"])  # 0 means "not stated"
        self.assertIsNone(data["salary_max"])
        self.assertEqual(data["location"], "Kansas")
        self.assertEqual(data["posted_date"], 1787356812)

    def test_eligibility(self):
        scraper = RemoteOKScraper(_source("Remote OK"))
        jobs = _load_json("remoteok_sample.json")
        self.assertTrue(scraper._is_wanted(jobs[0]))  # no restriction stated
        self.assertFalse(scraper._is_wanted(jobs[1]))  # Ubicación: LATAM
        self.assertFalse(scraper._is_wanted(jobs[2]))  # US-only

    def test_collect_adds_one_then_dedups(self):
        source = _source("Remote OK")
        scraper = RemoteOKScraper(source)
        scraper._get = lambda url, params=None: _load_json("remoteok_sample.json")
        result = scraper.collect()
        self.assertEqual(result["status"], "success")
        # fetch_jobs returns only kept jobs (Himalayas precedent):
        # 3 fetched, 2 filtered out (LATAM, US-only), 1 kept.
        self.assertEqual(result["jobs_found"], 1)
        self.assertEqual(result["jobs_added"], 1)
        self.assertEqual(Job.objects.count(), 1)
        self.assertEqual(Job.objects.get().title, "Principal Software Engineer")
        scraper._get = lambda url, params=None: _load_json("remoteok_sample.json")
        result = scraper.collect()
        self.assertEqual(result["jobs_added"], 0)
        self.assertEqual(result["duplicates_found"], 1)


# ---------------------------------------------------------------------------
# We Work Remotely
# ---------------------------------------------------------------------------


class WeWorkRemotelyTests(TestCase):
    def _entries(self):
        return feedparser.parse(_load_text("weworkremotely_sample.rss")).entries

    def test_split_title(self):
        self.assertEqual(
            WeWorkRemotelyScraper._split_title("Sanctuary Computer: Head of Technology"),
            ("Sanctuary Computer", "Head of Technology"),
        )
        self.assertEqual(WeWorkRemotelyScraper._split_title("No colon here"), ("", ""))

    def test_region_eligibility(self):
        check = WeWorkRemotelyScraper._region_is_eligible
        self.assertTrue(check("Anywhere in the World", ""))
        self.assertTrue(check("", "remote work"))
        self.assertFalse(check("Latin America Only", ""))
        self.assertFalse(check("California", ""))
        self.assertFalse(check("Anywhere in the World", "must be authorized to work in the United States"))

    def test_parse_job(self):
        scraper = WeWorkRemotelyScraper(_source("We Work Remotely"))
        entry = self._entries()[1]
        data = scraper.parse_job(entry)
        self.assertEqual(data["title"], "Head of Technology")
        self.assertEqual(data["company_name"], "Sanctuary Computer")
        self.assertEqual(data["location"], "Anywhere in the World")

    def test_collect_adds_one_then_dedups(self):
        source = _source("We Work Remotely")
        scraper = WeWorkRemotelyScraper(source)
        scraper._get_text = lambda url, params=None, accept="text/html": _load_text(
            "weworkremotely_sample.rss"
        )
        result = scraper.collect()
        self.assertEqual(result["status"], "success")
        # 2 fetched, 1 filtered out (Latin America Only), 1 kept.
        self.assertEqual(result["jobs_found"], 1)
        self.assertEqual(result["jobs_added"], 1)
        self.assertEqual(Job.objects.get().title, "Head of Technology")
        scraper._get_text = lambda url, params=None, accept="text/html": _load_text(
            "weworkremotely_sample.rss"
        )
        result = scraper.collect()
        self.assertEqual(result["jobs_added"], 0)
        self.assertEqual(result["duplicates_found"], 1)

    def test_one_bad_feed_does_not_kill_the_run(self):
        source = _source("We Work Remotely")
        scraper = WeWorkRemotelyScraper(source)

        def _get_text(url, params=None, accept="text/html"):
            if "devops" in url:
                raise ConnectionError("feed down")
            return _load_text("weworkremotely_sample.rss")

        scraper._get_text = _get_text
        result = scraper.collect()
        self.assertEqual(result["jobs_added"], 1)


# ---------------------------------------------------------------------------
# Jobicy
# ---------------------------------------------------------------------------


class JobicyTests(TestCase):
    def test_geo_eligibility(self):
        self.assertTrue(jobicy_eligible("Anywhere"))
        self.assertTrue(jobicy_eligible("Nepal"))
        self.assertFalse(jobicy_eligible("Europe"))
        self.assertFalse(jobicy_eligible("Japan, South Korea"))
        self.assertFalse(jobicy_eligible("Canada, USA"))

    def test_parse_job(self):
        scraper = JobicyScraper(_source("Jobicy"))
        data = scraper.parse_job(_load_json("jobicy_sample.json")["jobs"][0])
        self.assertEqual(data["title"], "System Engineer (Compute Node)")
        self.assertEqual(data["company_name"], "Nebius")
        self.assertEqual(data["source_job_id"], "167767")
        self.assertEqual(data["location"], "Europe")
        self.assertEqual(data["employment_type"], "Full-Time")
        self.assertEqual(data["deadline"], "2027-01-05T23:59:59+00:00")

    def test_collect_skips_all_restricted(self):
        # All three fixture jobs have a restrictive jobGeo.
        source = _source("Jobicy")
        scraper = JobicyScraper(source)
        scraper._get = lambda url, params=None: _load_json("jobicy_sample.json")
        result = scraper.collect()
        self.assertEqual(result["status"], "success")
        # All three fetched jobs have a restrictive jobGeo, so none
        # is kept (jobs_found counts kept jobs only).
        self.assertEqual(result["jobs_found"], 0)
        self.assertEqual(result["jobs_added"], 0)
        self.assertEqual(Job.objects.count(), 0)


# ---------------------------------------------------------------------------
# Remotive
# ---------------------------------------------------------------------------


class RemotiveTests(TestCase):
    def test_salary_text(self):
        self.assertEqual(_parse_salary_text("$57K - $67K"), (57000.0, 67000.0, "USD"))
        self.assertEqual(_parse_salary_text(""), (None, None, ""))
        self.assertEqual(_parse_salary_text("Competitive"), (None, None, ""))

    def test_location_eligibility(self):
        self.assertTrue(remotive_eligible("Worldwide"))
        self.assertTrue(remotive_eligible("Nepal"))
        self.assertFalse(remotive_eligible("Americas, LATAM, Canada, USA timezones"))

    def test_parse_job(self):
        scraper = RemotiveScraper(_source("Remotive"))
        data = scraper.parse_job(_load_json("remotive_sample.json")["jobs"][0])
        self.assertEqual(data["title"], "Python Developer")
        self.assertEqual(data["company_name"], "Example Corp")
        self.assertEqual(data["salary_min"], 57000.0)
        self.assertEqual(data["salary_max"], 67000.0)
        self.assertEqual(data["salary_currency"], "USD")
        self.assertEqual(data["employment_type"], "full time")
        self.assertEqual(data["source_job_id"], "123456")

    def test_collect_adds_one_then_dedups(self):
        source = _source("Remotive")
        scraper = RemotiveScraper(source)
        scraper._get = lambda url, params=None: _load_json("remotive_sample.json")
        result = scraper.collect()
        self.assertEqual(result["status"], "success")
        self.assertEqual(result["jobs_added"], 1)
        scraper._get = lambda url, params=None: _load_json("remotive_sample.json")
        result = scraper.collect()
        self.assertEqual(result["jobs_added"], 0)
        self.assertEqual(result["duplicates_found"], 1)

    def test_collect_command_uses_360_minute_interval(self):
        call_command(
            "collect_jobs",
            source="remotive",
            fixture=str(FIXTURES / "remotive_sample.json"),
            dry_run=True,
        )
        row = Source.objects.get(source_name="Remotive")
        self.assertEqual(row.collection_interval, 360)
        self.assertEqual(row.permission_status, "Authorized")


# ---------------------------------------------------------------------------
# Working Nomads
# ---------------------------------------------------------------------------


class WorkingNomadsTests(TestCase):
    def test_location_eligibility(self):
        self.assertTrue(nomads_eligible("Worldwide", ""))
        self.assertTrue(nomads_eligible("Nepal", ""))
        self.assertTrue(nomads_eligible("", ""))
        self.assertFalse(nomads_eligible("Europe, LATAM, APAC, the U.S., Canada", ""))
        self.assertFalse(nomads_eligible("Germany", ""))
        self.assertFalse(
            nomads_eligible(
                "Anywhere",
                "Residency in the United States for the last 3 consecutive years",
            )
        )

    def test_parse_job(self):
        scraper = WorkingNomadsScraper(_source("Working Nomads"))
        data = scraper.parse_job(_load_json("workingnomads_sample.json")[0])
        self.assertEqual(data["title"], "Senior Blockchain Developer")
        self.assertEqual(data["company_name"], "Lemon.io")
        self.assertEqual(data["source_job_id"], "2068767")
        self.assertEqual(data["location"], "Europe, LATAM, APAC, the U.S., Canada")

    def test_collect_skips_all_restricted(self):
        source = _source("Working Nomads")
        scraper = WorkingNomadsScraper(source)
        scraper._get = lambda url, params=None: _load_json("workingnomads_sample.json")
        result = scraper.collect()
        self.assertEqual(result["status"], "success")
        # Both fetched jobs are restricted (APAC-without-Nepal, Germany).
        self.assertEqual(result["jobs_found"], 0)
        self.assertEqual(result["jobs_added"], 0)
        self.assertEqual(Job.objects.count(), 0)


# ---------------------------------------------------------------------------
# JobsNepal
# ---------------------------------------------------------------------------


class JobsNepalTests(TestCase):
    def test_parse_listing_page(self):
        scraper = JobsNepalScraper(_source("JobsNepal", permission="Public access permitted"))
        found = scraper._parse_listing_page(_load_text("jobsnepal_homepage_sample.html"))
        self.assertEqual(len(found), 4)
        self.assertEqual(found[0]["title"], "IT Consultant")
        self.assertEqual(found[0]["company_name"], "BBC Media Action")
        self.assertEqual(found[0]["source_job_id"], "144807")
        self.assertEqual(found[1]["company_name"], "Maiti Nepal")

    def test_fetch_detail(self):
        scraper = JobsNepalScraper(_source("JobsNepal", permission="Public access permitted"))
        scraper._get_text = lambda url, params=None, accept="text/html": _load_text(
            "jobsnepal_detail_sample.html"
        )
        detail = scraper._fetch_detail("https://www.jobsnepal.com/it-consultant-144807")
        self.assertIsNotNone(detail)
        self.assertIn("BBC Media Action", detail["description"])
        self.assertEqual(detail["posted_date"], date(2026, 11, 2))
        self.assertEqual(detail["deadline"], date(2026, 11, 16))
        self.assertEqual(detail["location"], "Kathmandu, Nepal")

    def test_fetch_detail_returns_none_without_posted_line(self):
        scraper = JobsNepalScraper(_source("JobsNepal", permission="Public access permitted"))
        scraper._get_text = lambda url, params=None, accept="text/html": (
            "<html><body><p>Sealed quotation notice for supply of goods.</p></body></html>"
        )
        self.assertIsNone(
            scraper._fetch_detail("https://www.jobsnepal.com/request-for-quotation-1")
        )

    def test_tender_titles_are_skipped(self):
        """Tender/notice titles never reach a detail fetch."""
        from scrapers.sources.jobsnepal import _is_tender

        for title in (
            "Call for Bid for Supply of Solar Power Lamp Posts",
            "Request for Quotation for Office Furniture",
            "Expression of Interest for Consultancy Services",
            "Sealed Quotation for Printing Works",
        ):
            self.assertTrue(_is_tender(title), title)
        for title in ("IT Consultant", "Graphic Designer", "Software Engineer"):
            self.assertFalse(_is_tender(title), title)

    def test_collect_skips_tenders(self):
        """The fixture's 'Request for Quotation' is never collected."""
        source = _source("JobsNepal", permission="Public access permitted")
        scraper = JobsNepalScraper(source)
        requested: list[str] = []

        def _get_text(url, params=None, accept="text/html"):
            requested.append(url)
            if url == "https://www.jobsnepal.com/":
                return _load_text("jobsnepal_homepage_sample.html")
            if "it-consultant-144807" in url:
                return _load_text("jobsnepal_detail_sample.html")
            return "<html><body><p>Some other page.</p></body></html>"

        scraper._get_text = _get_text
        result = scraper.collect()
        self.assertEqual(result["status"], "success")
        self.assertNotIn(
            "https://www.jobsnepal.com/request-for-quotation-1", requested
        )
        self.assertEqual(Job.objects.filter(source_name="JobsNepal").count(), 1)

    def test_collect_adds_one_then_dedups(self):
        source = _source("JobsNepal", permission="Public access permitted")
        scraper = JobsNepalScraper(source)

        def _get_text(url, params=None, accept="text/html"):
            if url == "https://www.jobsnepal.com/":
                return _load_text("jobsnepal_homepage_sample.html")
            # Only the IT Consultant detail page is a dated job posting;
            # other detail URLs return a page without the posted line.
            if "it-consultant-144807" in url:
                return _load_text("jobsnepal_detail_sample.html")
            return "<html><body><p>Some other page.</p></body></html>"

        scraper._get_text = _get_text
        result = scraper.collect()
        self.assertEqual(result["status"], "success")
        self.assertEqual(result["jobs_added"], 1)
        self.assertEqual(Job.objects.get().title, "IT Consultant")
        self.assertEqual(Job.objects.get().company_name, "BBC Media Action")
        scraper._get_text = _get_text
        result = scraper.collect()
        self.assertEqual(result["jobs_added"], 0)
        self.assertEqual(result["duplicates_found"], 1)


# ---------------------------------------------------------------------------
# InternSathi
# ---------------------------------------------------------------------------


class InternSathiTests(TestCase):
    def test_detail_url_detection(self):
        self.assertTrue(
            _is_detail_url(
                "https://internsathi.com/internships/digital-marketing-intern-entrylevel-fulltime-onsite-10"
            )
        )
        self.assertFalse(_is_detail_url("https://internsathi.com/internships/digital-marketing"))
        self.assertFalse(_is_detail_url("https://internsathi.com/internships/recruitment"))
        self.assertFalse(_is_detail_url("https://internsathi.com/about-us"))

    def test_detail_urls_from_sitemap(self):
        scraper = InternSathiScraper(_source("InternSathi", permission="Public access permitted"))
        urls = scraper._detail_urls(_load_text("internsathi_sitemap_sample.xml"))
        self.assertEqual(len(urls), 2)
        self.assertTrue(all("/internships/" in url for url in urls))

    def test_fetch_detail(self):
        scraper = InternSathiScraper(_source("InternSathi", permission="Public access permitted"))
        scraper._get_text = lambda url, params=None, accept="text/html": _load_text(
            "internsathi_detail_sample.html"
        )
        detail = scraper._fetch_detail(
            "https://internsathi.com/internships/digital-marketing-intern-entrylevel-fulltime-onsite-10",
            "digital-marketing-intern-entrylevel-fulltime-onsite-10",
        )
        self.assertIsNotNone(detail)
        self.assertEqual(detail["title"], "Digital Marketing Intern")
        self.assertEqual(detail["company_name"], "Himalayan Luxury Holidays Pvt. Ltd")
        self.assertEqual(detail["location"], "Budhanilkantha 03")
        self.assertEqual(detail["posted_date"], date(2026, 11, 26))
        self.assertEqual(detail["deadline"], date(2026, 12, 12))
        self.assertIn("social media marketing", detail["description"])

    def test_fetch_detail_falls_back_to_title_tag_without_json_ld(self):
        """No JobPosting block: parse title/company/location from <title>."""
        scraper = InternSathiScraper(_source("InternSathi", permission="Public access permitted"))
        scraper._get_text = lambda url, params=None, accept="text/html": (
            "<html><head><title>SEO Intern at Acme Pvt. Ltd in Lalitpur | InternSathi</title>"
            "</head><body><h1>SEO Intern</h1></body></html>"
        )
        detail = scraper._fetch_detail(
            "https://internsathi.com/internships/seo-intern-entrylevel-fulltime-onsite-1",
            "seo-intern-entrylevel-fulltime-onsite-1",
        )
        self.assertIsNotNone(detail)
        self.assertEqual(detail["title"], "SEO Intern")
        self.assertEqual(detail["company_name"], "Acme Pvt. Ltd")
        self.assertEqual(detail["location"], "Lalitpur")
        self.assertIsNone(detail["posted_date"])

    def test_collect_skips_known_and_never_touches_disallowed_paths(self):
        source = _source("InternSathi", permission="Public access permitted")
        # The first sitemap job is already in the DB.
        Job.objects.create(
            title="Digital Marketing Intern",
            company_name="Himalayan Luxury Holidays Pvt. Ltd",
            normalized_title="digital marketing intern",
            job_category="Other IT Roles",
            source_name="InternSathi",
            source_job_id="digital-marketing-intern-entrylevel-fulltime-onsite-10",
            original_job_url="https://internsathi.com/internships/digital-marketing-intern-entrylevel-fulltime-onsite-10",
        )
        scraper = InternSathiScraper(source)
        requested: list[str] = []

        def _get_text(url, params=None, accept="text/html"):
            requested.append(url)
            if "sitemap.xml" in url:
                return _load_text("internsathi_sitemap_sample.xml")
            return _load_text("internsathi_detail_sample.html")

        scraper._get_text = _get_text
        result = scraper.collect()
        self.assertEqual(result["status"], "success")
        self.assertEqual(result["jobs_added"], 1)
        # The already-known job was not duplicated, and exactly one
        # new job was added.
        self.assertEqual(
            Job.objects.filter(
                source_name="InternSathi",
                source_job_id="digital-marketing-intern-entrylevel-fulltime-onsite-10",
            ).count(),
            1,
        )
        self.assertEqual(Job.objects.filter(source_name="InternSathi").count(), 2)
        for url in requested:
            self.assertNotIn("all-opportunities", url)
            self.assertNotIn("/api/", url)


# ---------------------------------------------------------------------------
# Registry guards
# ---------------------------------------------------------------------------


class RegistryTests(TestCase):
    def test_all_eight_registered(self):
        self.assertEqual(
            source_registry.registered_sources(),
            [
                "Himalayas",
                "InternSathi",
                "Jobicy",
                "JobsNepal",
                "Remote OK",
                "Remotive",
                "We Work Remotely",
                "Working Nomads",
            ],
        )

    def test_prohibited_and_permission_required_refused(self):
        prohibited = _source("Merojob", permission="Prohibited", enabled=False)
        with self.assertRaises(SourceNotCollectable):
            source_registry.get_scraper(prohibited)
        permission_required = _source(
            "JobsNepal", permission="Permission required", enabled=False
        )
        with self.assertRaises(SourceNotCollectable):
            source_registry.get_scraper(permission_required)

    def test_disabled_source_refused(self):
        source = _source("Himalayas", enabled=False)
        with self.assertRaises(SourceDisabled):
            source_registry.get_scraper(source)
