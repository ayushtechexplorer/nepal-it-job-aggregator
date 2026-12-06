"""Tests for scrapers/normalizer.py — pure functions, fixtures only."""

from datetime import date

from django.test import SimpleTestCase

from scrapers import normalizer


class TitleNormalizationTests(SimpleTestCase):
    def test_strips_and_lowercases(self):
        self.assertEqual(
            normalizer.normalize_title("  Senior   Python Developer "),
            "senior python developer",
        )

    def test_unifies_variants(self):
        self.assertEqual(normalizer.normalize_title("Python Dev"), "python developer")
        self.assertEqual(normalizer.normalize_title("Sr. Software Eng"), "senior software engineer")
        self.assertEqual(normalizer.normalize_title("Front-End Dev"), "frontend developer")
        self.assertEqual(normalizer.normalize_title("Jr. Backend Dev"), "junior backend developer")

    def test_empty_title(self):
        self.assertEqual(normalizer.normalize_title(""), "")


class CategoryTests(SimpleTestCase):
    def test_python_goes_to_python_and_backend(self):
        self.assertEqual(
            normalizer.classify_category("Python Developer"),
            "Python and Backend",
        )
        self.assertEqual(
            normalizer.classify_category("Django Developer"),
            "Python and Backend",
        )

    def test_backend_developer_is_web_but_backend_engineer_is_python(self):
        self.assertEqual(
            normalizer.classify_category("Backend Developer"),
            "Web Development",
        )
        self.assertEqual(
            normalizer.classify_category("Backend Engineer"),
            "Python and Backend",
        )

    def test_web_roles(self):
        for title in (
            "Frontend Developer",
            "React Developer",
            "Full Stack Developer",
            "Node.js Developer",
            "PHP Developer",
        ):
            with self.subTest(title=title):
                self.assertEqual(
                    normalizer.classify_category(title), "Web Development"
                )

    def test_software_roles(self):
        for title in (
            "Software Engineer",
            "Junior Software Engineer",
            "Mobile App Developer",
            "Android Developer",
        ):
            with self.subTest(title=title):
                self.assertEqual(
                    normalizer.classify_category(title), "Software Development"
                )

    def test_ai_and_data_roles(self):
        for title in ("Data Analyst", "Machine Learning Engineer", "Data Scientist"):
            with self.subTest(title=title):
                self.assertEqual(
                    normalizer.classify_category(title), "AI and Data"
                )

    def test_other_it_roles_default(self):
        for title in ("QA Engineer", "DevOps Engineer", "UI/UX Designer", "SEO Specialist"):
            with self.subTest(title=title):
                self.assertEqual(
                    normalizer.classify_category(title), "Other IT Roles"
                )

    def test_description_can_drive_category(self):
        # Title alone says nothing; the description says Python/Django.
        self.assertEqual(
            normalizer.classify_category(
                "Developer", "We build with Python and Django."
            ),
            "Python and Backend",
        )


class IsItJobTests(SimpleTestCase):
    def test_non_it_role_is_dropped(self):
        self.assertFalse(
            normalizer.is_it_job(
                "Content Marketing Manager",
                "Write blog posts.",
                source_categories=["Marketing"],
            )
        )

    def test_other_it_role_counts(self):
        self.assertTrue(normalizer.is_it_job("QA Engineer", "Manual testing."))
        self.assertTrue(
            normalizer.is_it_job(
                "Support Engineer", "", source_categories=["Support"]
            )
        )

    def test_skill_match_counts(self):
        self.assertTrue(
            normalizer.is_it_job(
                "Technical Writer", "Docs for our Python API.",
                skills=["Python"],
            )
        )

    def test_chat_support_slug_is_not_it(self):
        # Found live: "Chat-Support-Specialist" matched bare "support".
        self.assertFalse(
            normalizer.is_it_job(
                "Fan Chat Specialist",
                "",
                source_categories=[
                    "Chat-Support-Specialist", "Chat-Support-Agent",
                ],
            )
        )

    def test_ai_training_reviewer_is_not_it(self):
        # Found live: "AI-Quality-Assurance" matched bare "ai".
        self.assertFalse(
            normalizer.is_it_job(
                "Document Reviewer",
                "",
                source_categories=["Document-Review", "AI-Quality-Assurance"],
            )
        )

    def test_developer_slug_is_it(self):
        self.assertTrue(
            normalizer.is_it_job(
                "Flutter Developer",
                "",
                source_categories=[
                    "Flutter-Developer", "Mobile-Application-Developer",
                ],
            )
        )


class ExperienceTests(SimpleTestCase):
    def test_internship(self):
        self.assertEqual(
            normalizer.classify_experience("Python Developer Intern"), "Internship"
        )

    def test_junior(self):
        self.assertEqual(
            normalizer.classify_experience("Junior Django Developer"), "Junior"
        )

    def test_senior(self):
        self.assertEqual(
            normalizer.classify_experience("Senior Software Engineer"), "Senior"
        )

    def test_fresher(self):
        self.assertEqual(
            normalizer.classify_experience("Fresher Python Developer"), "Fresher"
        )
        self.assertEqual(
            normalizer.classify_experience(
                "Data Analyst", "0-1 years of experience welcome."
            ),
            "Fresher",
        )

    def test_entry_level(self):
        self.assertEqual(
            normalizer.classify_experience("Entry Level Software Engineer"),
            "Entry-level",
        )

    def test_years_of_experience(self):
        self.assertEqual(
            normalizer.classify_experience(
                "Software Engineer", "5+ years of experience required."
            ),
            "Experienced",
        )
        self.assertEqual(
            normalizer.classify_experience(
                "Backend Developer", "2-4 years of experience."
            ),
            "Mid-level",
        )
        self.assertEqual(
            normalizer.classify_experience(
                "Python Developer", "1-2 years of experience."
            ),
            "Junior",
        )

    def test_seniority_field(self):
        self.assertEqual(
            normalizer.classify_experience("Data Analyst", "", seniority="Junior"),
            "Junior",
        )
        self.assertEqual(
            normalizer.classify_experience("Engineer", "", seniority="Mid"),
            "Mid-level",
        )

    def test_seniority_list_takes_most_junior(self):
        # Found live: the Himalayas API returns seniority as a list.
        self.assertEqual(
            normalizer.classify_experience(
                "Engineer", "", seniority=["Senior", "Mid"]
            ),
            "Mid-level",
        )
        self.assertEqual(
            normalizer.classify_experience(
                "Developer", "", seniority=["Junior", "Senior"]
            ),
            "Junior",
        )

    def test_not_specified_when_unclear(self):
        # "Developer" alone must NOT be labelled fresher-friendly.
        self.assertEqual(
            normalizer.classify_experience("Python Developer"), "Not specified"
        )


class JobTypeAndArrangementTests(SimpleTestCase):
    def test_job_type_mapping(self):
        self.assertEqual(
            normalizer.classify_job_type("Full-time"), "full-time"
        )
        self.assertEqual(
            normalizer.classify_job_type("Contract"), "contract"
        )
        self.assertEqual(
            normalizer.classify_job_type("", "Python Developer Intern"),
            "internship",
        )
        self.assertEqual(normalizer.classify_job_type(None), "not specified")

    def test_remote_arrangement(self):
        self.assertEqual(
            normalizer.classify_work_arrangement("Remote — Worldwide"), "Remote"
        )
        self.assertEqual(
            normalizer.classify_work_arrangement("Kathmandu", "Hybrid role"),
            "Hybrid",
        )
        self.assertEqual(
            normalizer.classify_work_arrangement("Kathmandu office"), "Not specified"
        )


class LocationTests(SimpleTestCase):
    def test_nepal_city_mapping(self):
        self.assertEqual(normalizer.normalize_location("Kathmandu, Nepal"), "Kathmandu")
        self.assertEqual(normalizer.normalize_location("Pokhara"), "Pokhara")

    def test_unknown_location_kept(self):
        self.assertEqual(normalizer.normalize_location("Berlin"), "Berlin")
        self.assertEqual(normalizer.normalize_location("Nepal"), "Nepal - Other")


class SkillsTests(SimpleTestCase):
    def test_extracts_only_present_skills(self):
        skills = normalizer.extract_skills(
            "We use Python, Django and PostgreSQL. React is a plus."
        )
        self.assertEqual(skills, ["Python", "Django", "React", "PostgreSQL"])

    def test_go_is_case_sensitive(self):
        # Lowercase "go" is usually a verb, not the language.
        self.assertNotIn("Go", normalizer.extract_skills("go to market quickly"))
        self.assertIn("Go", normalizer.extract_skills("Go and Rust services"))


class SalaryAndDateTests(SimpleTestCase):
    def test_salary_parsing(self):
        self.assertEqual(
            normalizer.parse_salary(3000, 5000, "usd"), (3000.0, 5000.0, "USD")
        )

    def test_inverted_salary_is_swapped(self):
        self.assertEqual(
            normalizer.parse_salary(5000, 3000, "USD"), (3000.0, 5000.0, "USD")
        )

    def test_missing_salary_stays_missing(self):
        self.assertEqual(normalizer.parse_salary(None, None, None), (None, None, ""))
        self.assertEqual(normalizer.parse_salary("abc", None, "US"), (None, None, ""))

    def test_parse_unix_timestamp(self):
        self.assertEqual(normalizer.parse_date(1798761600), date(2027, 1, 1))

    def test_parse_iso_string(self):
        self.assertEqual(normalizer.parse_date("2026-12-01"), date(2026, 12, 1))

    def test_parse_bad_date_returns_none(self):
        self.assertIsNone(normalizer.parse_date(None))
        self.assertIsNone(normalizer.parse_date(""))
        self.assertIsNone(normalizer.parse_date("not a date"))
