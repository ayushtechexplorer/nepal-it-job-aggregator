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
from unittest import mock

import feedparser
from django.core.management import call_command
from django.test import TestCase

from jobs.models import Job, Source
from scrapers import normalizer
from scrapers import source_registry
from scrapers.base_scraper import BaseScraper, SourceDisabled, SourceNotCollectable
from scrapers.sources.internsathi import InternSathiScraper, _is_detail_url
from scrapers.sources.jobicy import JobicyScraper, _is_nepal_eligible as jobicy_eligible
from scrapers.sources.jobsnepal import JobsNepalScraper
from scrapers.sources.kumarijob import (
    KumariJobScraper,
    _parse_salary_text as kumari_parse_salary_text,
)
from scrapers.sources.merojob import MerojobScraper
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

    def test_it_officer_counts_as_it(self):
        # "IT Officer" is the standard Nepali title for an IT support
        # role (Merojob's "Finance and IT Officer"); "officer" alone
        # is not enough.
        self.assertTrue(normalizer.is_it_job("Finance and IT Officer", ""))
        self.assertTrue(normalizer.is_it_job("IT Officer", ""))
        self.assertFalse(normalizer.is_it_job("Finance Officer", ""))
        self.assertFalse(normalizer.is_it_job("Program Officer", ""))

    def test_support_and_engineer_titles_count_as_it(self):
        # Kumari Job titles that are IT roles but matched nothing
        # before (live sitemap 2026-12-06). Bare "engineer" must still
        # not pass — civil / electrical / mechanical engineers are not IT.
        self.assertTrue(normalizer.is_it_job("Software Support Officer", ""))
        self.assertTrue(
            normalizer.is_it_job("Technical Support Receptionist", "")
        )
        self.assertTrue(
            normalizer.is_it_job("Sales/Marketing Executive - IT Engineer", "")
        )
        self.assertTrue(normalizer.is_it_job("Network Engineer", ""))
        self.assertTrue(normalizer.is_it_job("AI Enablement Lead", ""))
        self.assertTrue(normalizer.is_it_job("Graphics Designer", ""))
        self.assertFalse(normalizer.is_it_job("Civil Engineer", ""))
        self.assertFalse(normalizer.is_it_job("Electrical Engineer", ""))
        self.assertFalse(normalizer.is_it_job("MEP Engineer", ""))
        self.assertFalse(normalizer.is_it_job("Customer Support Officer", ""))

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
        self.assertEqual(detail["location"], "Lalitpur")  # raw parse; normalize_job keeps it as Lalitpur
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
# Merojob
# ---------------------------------------------------------------------------


def _merojob_ld(title, company, deadline="2027-01-15", posted="2026-12-01"):
    """Minimal detail page with a JobPosting JSON-LD block."""
    return (
        "<html><head>"
        f"<title>{title} Job in Nepal - {company} | merojob</title>"
        '<script type="application/ld+json">'
        '{"@type": "JobPosting", '
        f'"title": "{title}", '
        f'"description": "{title} role. Python and Django work.", '
        '"datePosted": "' + posted + 'T04:34:44.808Z", '
        '"validThrough": "' + deadline + 'T10:15:00.000Z", '
        '"employmentType": ["FULL_TIME"], '
        '"hiringOrganization": {"@type": "Organization", '
        f'"name": "{company}"}}, '
        '"jobLocation": {"@type": "Place", "address": '
        '{"@type": "PostalAddress", "addressLocality": "Kathmandu, Nepal"}}}'
        "</script></head><body></body></html>"
    )


class MerojobTests(TestCase):
    def _scraper(self):
        return MerojobScraper(_source("Merojob", permission="Authorized"))

    def test_job_sitemap_url_from_index(self):
        scraper = self._scraper()
        url = scraper._job_sitemap_url(_load_text("merojob_sitemap_index_sample.xml"))
        self.assertEqual(
            url, "https://sg.merojob.com/sitemap-job_post-1.xml.gz"
        )

    def test_detail_urls_from_sitemap(self):
        scraper = self._scraper()
        urls = scraper._detail_urls(_load_text("merojob_job_sitemap_sample.xml"))
        self.assertEqual(len(urls), 3)
        self.assertIn("https://merojob.com/finance-and-it-officer-2", urls)
        self.assertIn("https://merojob.com/staff-nurse-300", urls)

    def test_fetch_detail(self):
        scraper = self._scraper()
        scraper._get_text = lambda url, params=None, accept="text/html": _load_text(
            "merojob_detail_sample.html"
        )
        detail = scraper._fetch_detail(
            "https://merojob.com/finance-and-it-officer-2",
            "finance-and-it-officer-2",
        )
        self.assertIsNotNone(detail)
        self.assertEqual(detail["title"], "Finance and IT Officer")
        self.assertEqual(
            detail["company_name"], "International Civil Society Organisation"
        )
        self.assertEqual(detail["location"], "Pokhara, Kaski")
        self.assertEqual(detail["posted_date"], date(2026, 12, 1))
        self.assertEqual(detail["deadline"], date(2027, 1, 15))
        self.assertEqual(detail["employment_type"], "full-time")
        self.assertIn("bookkeeping", detail["description"])

    def test_fetch_detail_falls_back_to_title_tag_without_json_ld(self):
        """No JobPosting block: parse title/company from <title>."""
        scraper = self._scraper()
        scraper._get_text = lambda url, params=None, accept="text/html": (
            "<html><head><title>SEO Specialist Job in Nepal - Acme Pvt. Ltd | "
            "merojob</title></head><body><h1>SEO Specialist</h1></body></html>"
        )
        detail = scraper._fetch_detail(
            "https://merojob.com/seo-specialist-1", "seo-specialist-1"
        )
        self.assertIsNotNone(detail)
        self.assertEqual(detail["title"], "SEO Specialist")
        self.assertEqual(detail["company_name"], "Acme Pvt. Ltd")
        self.assertEqual(detail["location"], "Nepal")
        self.assertIsNone(detail["posted_date"])

    def test_expired_listings_are_skipped(self):
        scraper = self._scraper()
        self.assertFalse(
            scraper._is_wanted(
                {
                    "title": "Finance and IT Officer",
                    "description": "Python and Django work.",
                    "deadline": date(2026, 11, 27),
                }
            )
        )
        self.assertTrue(
            scraper._is_wanted(
                {
                    "title": "Finance and IT Officer",
                    "description": "Python and Django work.",
                    "deadline": date(2027, 1, 15),
                }
            )
        )

    def test_gzipped_sitemap_is_decompressed(self):
        """The job sitemap is served as .xml.gz; plain XML also works."""
        import gzip
        from types import SimpleNamespace

        scraper = self._scraper()
        raw = _load_text("merojob_job_sitemap_sample.xml").encode("utf-8")
        scraper._request = lambda url, params=None, accept="application/xml": (
            SimpleNamespace(content=gzip.compress(raw))
        )
        text = scraper._fetch_job_sitemap(
            "https://sg.merojob.com/sitemap-job_post-1.xml.gz"
        )
        self.assertIn("finance-and-it-officer-2", text)
        scraper._request = lambda url, params=None, accept="application/xml": (
            SimpleNamespace(content=raw)
        )
        self.assertIn(
            "finance-and-it-officer-2",
            scraper._fetch_job_sitemap(
                "https://sg.merojob.com/sitemap-job_post-1.xml.gz"
            ),
        )

    def _collect_scraper(self, source=None):
        if source is None:
            source = _source("Merojob", permission="Authorized")
        scraper = MerojobScraper(source)
        requested: list[str] = []

        def _get_text(url, params=None, accept="text/html"):
            requested.append(url)
            if url == "https://merojob.com/sitemap.xml":
                return _load_text("merojob_sitemap_index_sample.xml")
            if "finance-and-it-officer-2" in url:
                return _load_text("merojob_detail_sample.html")
            if "staff-nurse-300" in url:
                return _merojob_ld(
                    "Staff Nurse", "City Hospital", deadline="2027-01-15"
                ).replace("Python and Django work.", "Patient care and ward duty.")
            if "graphic-designer-1604" in url:
                return _merojob_ld("Graphic Designer", "Design Studio Nepal")
            return "<html><body><p>Some other page.</p></body></html>"

        scraper._get_text = _get_text
        scraper._fetch_job_sitemap = lambda url: _load_text(
            "merojob_job_sitemap_sample.xml"
        )
        return scraper, requested

    def test_collect_adds_it_jobs_and_second_run_fetches_nothing(self):
        scraper, requested = self._collect_scraper()
        result = scraper.collect()
        self.assertEqual(result["status"], "success")
        # 3 sitemap URLs: nurse is not IT, the other two are.
        self.assertEqual(result["jobs_added"], 2)
        self.assertEqual(Job.objects.filter(source_name="Merojob").count(), 2)
        self.assertEqual(
            set(
                Job.objects.filter(source_name="Merojob").values_list(
                    "title", flat=True
                )
            ),
            {"Finance and IT Officer", "Graphic Designer"},
        )
        self.assertEqual(Job.objects.get(title="Graphic Designer").company_name,
                         "Design Studio Nepal")
        # Second run: both collected slugs are already known, so their
        # detail pages are not fetched again. The rejected nurse slug
        # is not in the database, so it is re-checked and rejected
        # again — nothing added, nothing found.
        fetched_before = len(requested)
        result = scraper.collect()
        new_requests = requested[fetched_before:]
        self.assertEqual(result["jobs_added"], 0)
        self.assertEqual(result["jobs_found"], 0)
        self.assertNotIn(
            "https://merojob.com/finance-and-it-officer-2", new_requests
        )
        self.assertNotIn(
            "https://merojob.com/graphic-designer-1604", new_requests
        )
        self.assertEqual(Job.objects.filter(source_name="Merojob").count(), 2)

    def test_collect_skips_known_slugs_without_fetching(self):
        source = _source("Merojob", permission="Authorized")
        Job.objects.create(
            title="Finance and IT Officer",
            company_name="International Civil Society Organisation",
            normalized_title="finance and it officer",
            job_category="Other IT Roles",
            source_name="Merojob",
            source_job_id="finance-and-it-officer-2",
            original_job_url="https://merojob.com/finance-and-it-officer-2",
        )
        scraper, requested = self._collect_scraper(source)
        result = scraper.collect()
        self.assertEqual(result["status"], "success")
        self.assertEqual(result["jobs_added"], 1)
        self.assertNotIn(
            "https://merojob.com/finance-and-it-officer-2", requested
        )
        self.assertEqual(Job.objects.filter(source_name="Merojob").count(), 2)


# ---------------------------------------------------------------------------
# Kumari Job
# ---------------------------------------------------------------------------


def _kumari_ld(title, company, deadline="2027-01-15", posted="2026-12-01"):
    """Minimal detail page with a well-formed JobPosting JSON-LD block."""
    return (
        "<html><head>"
        f"<title>{title} Jobs In Nepal | {company}</title>"
        '<script type="application/ld+json">'
        '{"@type": "JobPosting", '
        f'"title": "{title}", '
        f'"description": "{title} role. Python and Django work.", '
        '"datePosted": "' + posted + '", '
        '"validThrough": "' + deadline + 'T00:00:00+05:45", '
        '"employmentType": "FULL_TIME", '
        '"hiringOrganization": {"@type": "Organization", '
        f'"name": "{company}"}}, '
        '"jobLocation": {"@type": "Place", "address": '
        '{"@type": "PostalAddress", "addressLocality": "Kathmandu", '
        '"addressCountry": "NP"}}}'
        "</script></head><body>"
        '<span class="overview-label d-sm-block text-secondary">Salary</span> '
        '<span class="overview-value d-sm-block text-dark fw-medium fw-sm-semibold fs-14"> Nrs. 30K-40K Monthly </span>'
        '<span class="overview-label d-sm-block text-secondary">Job Level</span> '
        '<span class="overview-value d-sm-block text-dark fw-medium fw-sm-semibold fs-14"> Mid Level </span>'
        "</body></html>"
    )


class KumariJobTests(TestCase):
    def _scraper(self):
        return KumariJobScraper(_source("Kumari Job", permission="Authorized"))

    def test_jobs_sitemap_url_from_index(self):
        scraper = self._scraper()
        url = scraper._jobs_sitemap_url(
            _load_text("kumarijob_sitemap_index_sample.xml")
        )
        self.assertEqual(url, "https://www.kumarijob.com/sitemap-jobs.xml")

    def test_detail_entries_sorted_newest_first(self):
        scraper = self._scraper()
        entries = scraper._detail_entries(
            _load_text("kumarijob_jobs_sitemap_sample.xml")
        )
        self.assertEqual(len(entries), 4)
        self.assertEqual(
            [url.rsplit("/", 1)[-1] for url, _ in entries],
            [
                "78565-software-support-officer-1",
                "78555-receptionist-cum-accountant-1",
                "78155-it-officer-1",
                "78540-ai-enablement-lead-1",
            ],
        )

    def test_job_id_from_url(self):
        scraper = self._scraper()
        self.assertEqual(
            scraper._job_id(
                "https://www.kumarijob.com/megatech-group/78155-it-officer-1"
            ),
            "78155",
        )
        self.assertIsNone(scraper._job_id("https://www.kumarijob.com/job-listing"))

    def test_fetch_detail_malformed_json_ld(self):
        """The live block is malformed — fields come from regexes."""
        scraper = self._scraper()
        scraper._get_text = lambda url, params=None, accept="text/html": _load_text(
            "kumarijob_detail_sample.html"
        )
        detail = scraper._fetch_detail(
            "https://www.kumarijob.com/megatech-group/78155-it-officer-1",
            "78155",
        )
        self.assertIsNotNone(detail)
        self.assertEqual(detail["title"], "IT Officer")
        self.assertEqual(detail["company_name"], "Megatech Group Pvt. Ltd.")
        self.assertEqual(detail["location"], "Kathmandu")
        self.assertEqual(detail["posted_date"], date(2026, 11, 27))
        self.assertEqual(detail["deadline"], date(2026, 12, 11))
        self.assertEqual(detail["employment_type"], "full-time")
        self.assertEqual(detail["seniority"], "Mid Level")
        self.assertEqual(detail["salary_min"], 30000.0)
        self.assertEqual(detail["salary_max"], 40000.0)
        self.assertEqual(detail["salary_currency"], "NPR")
        self.assertIn("Odoo", detail["description"])

    def test_fetch_detail_falls_back_to_title_tag_without_json_ld(self):
        """No JobPosting block: parse title/company from <title>."""
        scraper = self._scraper()
        scraper._get_text = lambda url, params=None, accept="text/html": (
            "<html><head><title>SEO Specialist Jobs In Nepal | Acme Pvt. Ltd."
            "</title></head><body><h1>SEO Specialist</h1></body></html>"
        )
        detail = scraper._fetch_detail(
            "https://www.kumarijob.com/acme/99999-seo-specialist-1", "99999"
        )
        self.assertIsNotNone(detail)
        self.assertEqual(detail["title"], "SEO Specialist")
        self.assertEqual(detail["company_name"], "Acme Pvt. Ltd.")
        self.assertEqual(detail["location"], "Nepal")
        self.assertIsNone(detail["posted_date"])

    def test_request_uses_a_fresh_session(self):
        """Kumari Job drops reused keep-alive connections — every
        request gets a fresh session (verified live: the 2nd request
        on one session hangs until the 60s read timeout)."""
        import scrapers.sources.kumarijob as kj

        created: list = []

        class FakeSession:
            def __init__(self):
                created.append(self)

            def close(self):
                pass

        real_session = kj.requests.Session
        kj.requests.Session = FakeSession
        try:
            scraper = self._scraper()
            with mock.patch.object(
                BaseScraper, "_request", return_value=None
            ):
                scraper._request("https://example.com/")
                scraper._request("https://example.com/")
            # __init__ + one fresh session per _request call.
            self.assertEqual(len(created), 3)
        finally:
            kj.requests.Session = real_session

    def test_salary_text(self):
        self.assertEqual(
            kumari_parse_salary_text("Nrs. 30K-40K Monthly"),
            (30000.0, 40000.0, "NPR"),
        )
        self.assertEqual(
            kumari_parse_salary_text("Nrs. 50K"), (50000.0, 50000.0, "NPR")
        )
        self.assertEqual(
            kumari_parse_salary_text("$1,200 - $1,500"), (1200.0, 1500.0, "USD")
        )
        self.assertEqual(
            kumari_parse_salary_text("Nrs. (AED 1,800–2,500) Monthly"),
            (1800.0, 2500.0, "AED"),
        )
        self.assertEqual(
            kumari_parse_salary_text("Negotiable"), (None, None, "")
        )
        self.assertEqual(kumari_parse_salary_text(""), (None, None, ""))

    def test_expired_listings_are_skipped(self):
        scraper = self._scraper()
        self.assertFalse(
            scraper._is_wanted(
                {
                    "title": "IT Officer",
                    "description": "Python and Django work.",
                    "deadline": date(2026, 11, 27),
                }
            )
        )
        self.assertTrue(
            scraper._is_wanted(
                {
                    "title": "IT Officer",
                    "description": "Python and Django work.",
                    "deadline": date(2027, 1, 15),
                }
            )
        )

    def _collect_scraper(self, source=None):
        if source is None:
            source = _source("Kumari Job", permission="Authorized")
        scraper = KumariJobScraper(source)
        requested: list[str] = []

        def _get_text(url, params=None, accept="text/html"):
            requested.append(url)
            if url == "https://www.kumarijob.com/sitemap.xml":
                return _load_text("kumarijob_sitemap_index_sample.xml")
            if "sitemap-jobs.xml" in url:
                return _load_text("kumarijob_jobs_sitemap_sample.xml")
            if "78155-it-officer-1" in url:
                return _load_text("kumarijob_detail_sample.html")
            if "78565-software-support-officer-1" in url:
                return _kumari_ld("Software Support Officer", "Global Tech Solution")
            if "78540-ai-enablement-lead-1" in url:
                return _kumari_ld("AI Enablement Lead", "Cloud Tech Nepal")
            if "78555-receptionist-cum-accountant-1" in url:
                return _kumari_ld(
                    "Receptionist cum Accountant", "Nepal Development Consultants"
                ).replace("Python and Django work.", "Front desk and bookkeeping.")
            return "<html><body><p>Some other page.</p></body></html>"

        scraper._get_text = _get_text
        return scraper, requested

    def test_collect_adds_it_jobs_and_second_run_fetches_nothing(self):
        scraper, requested = self._collect_scraper()
        result = scraper.collect()
        self.assertEqual(result["status"], "success")
        # 4 sitemap URLs: the receptionist is not IT, the other three are.
        self.assertEqual(result["jobs_added"], 3)
        self.assertEqual(Job.objects.filter(source_name="Kumari Job").count(), 3)
        self.assertEqual(
            set(
                Job.objects.filter(source_name="Kumari Job").values_list(
                    "title", flat=True
                )
            ),
            {"IT Officer", "Software Support Officer", "AI Enablement Lead"},
        )
        officer = Job.objects.get(title="IT Officer")
        self.assertEqual(officer.company_name, "Megatech Group Pvt. Ltd.")
        self.assertEqual(officer.salary_min, 30000.0)
        self.assertEqual(officer.salary_max, 40000.0)
        self.assertEqual(officer.salary_currency, "NPR")
        # The non-IT receptionist slug is never fetched at all — the
        # slug pre-filter skips it without spending a request.
        self.assertNotIn(
            "https://www.kumarijob.com/nepal-development-consultants/78555-receptionist-cum-accountant-1",
            requested,
        )
        # Second run: all three collected ids are already known, so
        # their detail pages are not fetched again. The receptionist
        # slug is skipped by the pre-filter without a request, so
        # nothing is added and nothing is found.
        fetched_before = len(requested)
        result = scraper.collect()
        new_requests = requested[fetched_before:]
        self.assertEqual(result["jobs_added"], 0)
        self.assertEqual(result["jobs_found"], 0)
        self.assertNotIn(
            "https://www.kumarijob.com/megatech-group/78155-it-officer-1",
            new_requests,
        )
        self.assertNotIn(
            "https://www.kumarijob.com/global-tech-solution-pvt-ltd/78565-software-support-officer-1",
            new_requests,
        )
        self.assertEqual(Job.objects.filter(source_name="Kumari Job").count(), 3)

    def test_collect_skips_known_ids_without_fetching(self):
        source = _source("Kumari Job", permission="Authorized")
        Job.objects.create(
            title="IT Officer",
            company_name="Megatech Group Pvt. Ltd.",
            normalized_title="it officer",
            job_category="Other IT Roles",
            source_name="Kumari Job",
            source_job_id="78155",
            original_job_url="https://www.kumarijob.com/megatech-group/78155-it-officer-1",
        )
        scraper, requested = self._collect_scraper(source)
        result = scraper.collect()
        self.assertEqual(result["status"], "success")
        self.assertEqual(result["jobs_added"], 2)
        self.assertNotIn(
            "https://www.kumarijob.com/megatech-group/78155-it-officer-1",
            requested,
        )
        self.assertEqual(Job.objects.filter(source_name="Kumari Job").count(), 3)


# ---------------------------------------------------------------------------
# Registry guards
# ---------------------------------------------------------------------------


class RegistryTests(TestCase):
    def test_all_thirteen_registered(self):
        self.assertEqual(
            source_registry.registered_sources(),
            [
                "Himalayas",
                "InternSathi",
                "JobAxle",
                "Jobicy",
                "JobsNepal",
                "Kumari Job",
                "Mero Rojgari",
                "Merojob",
                "Remote OK",
                "Remotive",
                "SathiJob",
                "We Work Remotely",
                "Working Nomads",
            ],
        )

    def test_authorized_merorojgari_returns_a_scraper(self):
        from scrapers.sources.merorojgari import MeroRojgariScraper

        source = _source("Mero Rojgari", permission="Authorized")
        scraper = source_registry.get_scraper(source)
        self.assertIsInstance(scraper, MeroRojgariScraper)
        self.assertEqual(scraper.permission_status, "Authorized")

    def test_authorized_jobaxle_returns_a_scraper(self):
        from scrapers.sources.jobaxle import JobAxleScraper

        source = _source("JobAxle", permission="Authorized")
        scraper = source_registry.get_scraper(source)
        self.assertIsInstance(scraper, JobAxleScraper)
        self.assertEqual(scraper.permission_status, "Authorized")

    def test_authorized_merojob_returns_a_scraper(self):
        source = _source("Merojob", permission="Authorized")
        scraper = source_registry.get_scraper(source)
        self.assertIsInstance(scraper, MerojobScraper)
        self.assertEqual(scraper.permission_status, "Authorized")

    def test_authorized_kumarijob_returns_a_scraper(self):
        source = _source("Kumari Job", permission="Authorized")
        scraper = source_registry.get_scraper(source)
        self.assertIsInstance(scraper, KumariJobScraper)
        self.assertEqual(scraper.permission_status, "Authorized")

    def test_prohibited_and_permission_required_refused(self):
        prohibited = _source("LinkedIn Jobs", permission="Prohibited", enabled=False)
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
