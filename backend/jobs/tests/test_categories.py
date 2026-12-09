"""Tests for the 8-category taxonomy (user-approved switch, 2026-12-07).

The 12 categories are replaced by: Software Development,
Web Development, Mobile App Development, AI & Data, QA & Testing,
DevOps & Cloud, Cybersecurity & Networking, UI/UX & Graphic Design,
plus Other IT Roles as the fallback only.

Rule under test (see scrapers/normalizer.py): the title decides
first — a specific phrase in the title beats a generic role word in
the same title, and a title that names a role is never overridden by
a passing mention in the description. Only a generic title
("Developer", "Engineer", "Intern") is classified by its
description's wording (tech-combination rules), and a non-tech title
("Sales Engineer", "Marketing Manager") is never classified by its
description at all. Python alone is never Web Development.
"""

from django.test import SimpleTestCase, TestCase
from rest_framework.test import APIClient

from jobs.models import Job
from scrapers import normalizer

SOFTWARE = "Software Development"
WEB = "Web Development"
MOBILE = "Mobile App Development"
AI_DATA = "AI & Data"
QA = "QA & Testing"
DEVOPS = "DevOps & Cloud"
CYBER = "Cybersecurity & Networking"
UIUX = "UI/UX & Graphic Design"
OTHER = "Other IT Roles"


class TitleCategoryTests(SimpleTestCase):
    """Every role on the user's list, by title alone."""

    def test_all_eight_by_title(self):
        cases = {
            "Software Engineer": SOFTWARE,
            "Java Software Engineer": SOFTWARE,
            "Python Developer": SOFTWARE,
            "Frontend Developer": WEB,
            "Backend Developer": WEB,
            "Full Stack Developer": WEB,
            "Web Developer": WEB,
            "Junior Website Developer": WEB,
            "Website Developer": WEB,
            "React Developer": WEB,
            "Django Developer": WEB,
            "Python Django Developer": WEB,
            "Python Backend Developer": WEB,
            "Android Developer": MOBILE,
            "iOS Developer": MOBILE,
            "Flutter Developer": MOBILE,
            "React Native Developer": MOBILE,
            "Machine Learning Engineer": AI_DATA,
            "AI Engineer": AI_DATA,
            "Data Analyst": AI_DATA,
            "Data Scientist": AI_DATA,
            "Data Engineer": AI_DATA,
            "Database Administrator": AI_DATA,
            "SQL Developer": AI_DATA,
            "Manual Tester": QA,
            "QA Engineer": QA,
            "QA Intern": QA,
            "Automation Tester": QA,
            "Software Tester": QA,
            "Selenium Automation Tester": QA,
            "DevOps Engineer": DEVOPS,
            "Cloud Engineer": DEVOPS,
            "Site Reliability Engineer": DEVOPS,
            "AWS DevOps Engineer": DEVOPS,
            "Security Analyst": CYBER,
            "Penetration Tester": CYBER,
            "Cyber Evaluations Engineer": CYBER,
            "Security Engineer": CYBER,
            "SOC Analyst": CYBER,
            "Network Engineer": CYBER,
            "System Administrator": CYBER,
            "IT Support": CYBER,
            "Technical Support Engineer": CYBER,
            "UI Designer": UIUX,
            "UX Designer": UIUX,
            "Product Designer": UIUX,
            "Web Designer": UIUX,
            "Figma UI Designer": UIUX,
            "Graphic Designer": UIUX,
        }
        for title, expected in cases.items():
            with self.subTest(title=title):
                self.assertEqual(normalizer.classify_category(title), expected)

    def test_required_example_jobs(self):
        # The exact examples from the brief.
        cases = {
            "Python Django Developer": WEB,
            "React Developer": WEB,
            "Python Backend Developer": WEB,
            "Java Software Engineer": SOFTWARE,
            "Flutter Developer": MOBILE,
            "Machine Learning Engineer": AI_DATA,
            "Selenium Automation Tester": QA,
            "AWS DevOps Engineer": DEVOPS,
            "Figma UI Designer": UIUX,
        }
        for title, expected in cases.items():
            with self.subTest(title=title):
                self.assertEqual(normalizer.classify_category(title), expected)

    def test_dropped_categories_fall_to_other(self):
        # Game, management and technical-writing roles fit none of
        # the 8 categories: never forced into a wrong bucket.
        for title in (
            "Game Developer",
            "Unity Developer",
            "IT Project Manager",
            "Business Analyst",
            "Product Manager",
            "Scrum Master",
            "Technical Writer",
            "Documentation Specialist",
        ):
            with self.subTest(title=title):
                self.assertEqual(normalizer.classify_category(title), OTHER)


class TechCombinationTests(SimpleTestCase):
    """Pass 3: tech combinations decide generic titles only."""

    def test_python_django_is_web_python_alone_is_not(self):
        self.assertEqual(
            normalizer.classify_category(
                "Developer", "Build web apps with Python and Django."
            ),
            WEB,
        )
        self.assertEqual(
            normalizer.classify_category(
                "Developer", "Write Python scripts and services."
            ),
            SOFTWARE,
        )

    def test_python_tensorflow_is_ai_data(self):
        self.assertEqual(
            normalizer.classify_category(
                "Developer", "Train models with Python and TensorFlow."
            ),
            AI_DATA,
        )
        self.assertEqual(
            normalizer.classify_category(
                "Engineer", "Python, Pandas and NumPy data work."
            ),
            AI_DATA,
        )

    def test_python_selenium_is_qa(self):
        self.assertEqual(
            normalizer.classify_category(
                "Developer", "Automate tests with Python and Selenium."
            ),
            QA,
        )

    def test_web_stack_words_are_web(self):
        for description in (
            "Build interfaces with React and TypeScript.",
            "Laravel and PHP backend work.",
            "WordPress sites with HTML and CSS.",
        ):
            with self.subTest(description=description):
                self.assertEqual(
                    normalizer.classify_category("Developer", description), WEB
                )

    def test_preferred_skill_does_not_decide(self):
        # TensorFlow mentioned only as a nice-to-have must not pull
        # a Python job into AI & Data.
        self.assertEqual(
            normalizer.classify_category(
                "Developer",
                "Write Python services. TensorFlow experience is a plus.",
            ),
            SOFTWARE,
        )
        # ...and a skill that only appears in the skills list, never
        # in the text, decides nothing either.
        self.assertEqual(
            normalizer.classify_category(
                "Developer",
                "Write Python services.",
                required_skills=["TensorFlow"],
            ),
            SOFTWARE,
        )

    def test_skills_and_responsibilities_feed_the_classifier(self):
        self.assertEqual(
            normalizer.classify_category(
                "Developer",
                "",
                required_skills=["Django"],
                responsibilities="Build Django web applications.",
            ),
            WEB,
        )


class DescriptionCategoryTests(SimpleTestCase):
    """Classification by the description's wording, for generic titles."""

    def test_generic_developer_with_flutter_description_is_mobile(self):
        self.assertEqual(
            normalizer.classify_category(
                "Developer", "Build mobile apps with Flutter and Dart."
            ),
            MOBILE,
        )

    def test_generic_engineer_with_docker_description_is_devops(self):
        self.assertEqual(
            normalizer.classify_category(
                "Engineer", "Run Docker and Kubernetes in production."
            ),
            DEVOPS,
        )

    def test_generic_intern_with_testing_description_is_qa(self):
        self.assertEqual(
            normalizer.classify_category(
                "Intern", "Manual testing and test automation with Selenium."
            ),
            QA,
        )

    def test_role_restated_at_top_of_description_decides(self):
        self.assertEqual(
            normalizer.classify_category(
                "Engineer",
                "We are hiring a DevOps Engineer to own our CI/CD.",
            ),
            DEVOPS,
        )


class AmbiguousCategoryTests(SimpleTestCase):
    """The documented tie-breaks."""

    def test_software_engineer_with_ml_in_description_stays_software(self):
        # Rule: a title that names a role is never overridden by a
        # passing mention in the description.
        self.assertEqual(
            normalizer.classify_category(
                "Software Engineer",
                "We use machine learning models in production.",
            ),
            SOFTWARE,
        )

    def test_software_engineer_machine_learning_in_title_is_ai(self):
        # ...unless the AI wording is in the title itself.
        self.assertEqual(
            normalizer.classify_category(
                "Software Engineer, Machine Learning", "Build ML models."
            ),
            AI_DATA,
        )

    def test_web_designer_is_uiux_not_web(self):
        self.assertEqual(
            normalizer.classify_category("Web Designer"), UIUX
        )

    def test_penetration_tester_is_cyber_not_qa(self):
        self.assertEqual(
            normalizer.classify_category("Penetration Tester"), CYBER
        )

    def test_data_engineer_is_ai_data_not_software(self):
        self.assertEqual(
            normalizer.classify_category("Data Engineer"), AI_DATA
        )

    def test_flutter_developer_is_mobile_not_web_or_software(self):
        self.assertEqual(
            normalizer.classify_category("Flutter Developer"), MOBILE
        )

    def test_software_engineer_web_and_marketing_is_software(self):
        # "Marketing" is a domain here, not the role: the guard only
        # fires on non-tech role phrases like "sales engineer".
        self.assertEqual(
            normalizer.classify_category("Software Engineer, Web & Marketing"),
            SOFTWARE,
        )

    def test_sales_engineer_with_security_description_is_other(self):
        # Non-tech titles are never classified by their description:
        # a sales job whose product description mentions security is
        # not a security job.
        self.assertEqual(
            normalizer.classify_category(
                "Sales Engineer",
                "Sell our security platform with firewall and SIEM.",
            ),
            OTHER,
        )

    def test_marketing_manager_with_cloud_description_is_other(self):
        self.assertEqual(
            normalizer.classify_category(
                "Marketing Manager",
                "Cloud and DevOps products for enterprise buyers.",
            ),
            OTHER,
        )

    def test_seo_it_officer_content_writer_are_other(self):
        for title in ("SEO Specialist", "IT Officer", "Content Writer",
                      "Digital Marketing Intern"):
            with self.subTest(title=title):
                self.assertEqual(normalizer.classify_category(title), OTHER)


class ConfidenceTests(SimpleTestCase):
    """classify_with_confidence: high / medium / low."""

    def test_clear_title_with_matching_responsibilities_is_high(self):
        category, confidence = normalizer.classify_with_confidence(
            "Machine Learning Engineer",
            "Build ML models.",
            responsibilities="Train machine learning models with PyTorch.",
        )
        self.assertEqual((category, confidence), (AI_DATA, "high"))

    def test_clear_title_without_corroboration_is_medium(self):
        category, confidence = normalizer.classify_with_confidence(
            "React Developer", ""
        )
        self.assertEqual((category, confidence), (WEB, "medium"))

    def test_generic_title_with_relevant_tech_is_medium(self):
        category, confidence = normalizer.classify_with_confidence(
            "Developer", "Build web apps with Python and Django."
        )
        self.assertEqual((category, confidence), (WEB, "medium"))

    def test_insufficient_info_is_low_and_other(self):
        category, confidence = normalizer.classify_with_confidence(
            "Generalist Expert", "Varied work."
        )
        self.assertEqual((category, confidence), (OTHER, "low"))

    def test_conflicting_info_is_low_but_title_still_wins(self):
        # The description opens with a different specific role, but
        # the titled role is never overridden.
        category, confidence = normalizer.classify_with_confidence(
            "Software Engineer",
            "We are hiring a DevOps Engineer to own our CI/CD.",
        )
        self.assertEqual(category, SOFTWARE)
        self.assertEqual(confidence, "low")

    def test_sathijob_junior_website_developer_is_it_and_web(self):
        # Live regression 2026-12-07: SathiJob's Junior Website
        # Developer (ID-1281, deadline 2026-12-22) was skipped as
        # non-IT because "website developer" was not a known role
        # phrase, while "web developer" was.
        description = (
            "We are looking for an attentive, disciplined, and "
            "proactive Junior Website Developer to build and manage "
            "lightweight websites using AI-powered website-building "
            "tools provided by the company."
        )
        self.assertTrue(
            normalizer.is_it_job("Junior Website Developer", description)
        )
        category, _confidence = normalizer.classify_with_confidence(
            "Junior Website Developer", description
        )
        self.assertEqual(category, WEB)


class PhraseGapRegressionTests(SimpleTestCase):
    """Real jobs the classifier skipped or misfiled, found in the
    2026-12-07 audit. Every phrase added to normalizer.py in that
    audit has one test here, using the real title and description.
    Titles that must stay out (medical Application Specialist) have
    a test too, so a future phrase cannot admit them."""

    def test_ai_trainer_specialist_is_ai_data(self):
        category, _ = normalizer.classify_with_confidence(
            "AI Trainer Specialist",
            "AI Trainer Specialist About the Role What if your attention "
            "to detail could directly influence how AI thinks, responds, "
            "and improves?",
        )
        self.assertEqual(category, AI_DATA)

    def test_ai_enablement_lead_is_ai_data(self):
        category, _ = normalizer.classify_with_confidence(
            "AI Enablement Lead",
            "The role involves selecting AI tools, establishing best "
            "practices, mentoring engineering teams, and ensuring the "
            "responsible use of AI technologies across the organization.",
        )
        self.assertEqual(category, AI_DATA)

    def test_research_engineer_pretraining_is_ai_data(self):
        category, _ = normalizer.classify_with_confidence(
            "Research Engineer / Scientist, Pre-training",
            "Headquarters: Remote-Friendly (Travel-Required) | San "
            "Francisco, CA About Anthropic Anthropic's mission is to "
            "create reliable, interpretable, and steerable AI systems.",
        )
        self.assertEqual(category, AI_DATA)

    def test_salesforce_ai_integration_engineer_is_ai_data(self):
        category, _ = normalizer.classify_with_confidence(
            "Senior Salesforce AI Integration Engineer / Architect",
            "We are seeking a highly skilled, hands-on engineer to drive "
            "the next generation of an enterprise automation ecosystem, "
            "bridging internal data architectures with Salesforce's "
            "advanced agentic capabilities.",
        )
        self.assertEqual(category, AI_DATA)

    def test_principal_infrastructure_engineer_is_devops(self):
        category, _ = normalizer.classify_with_confidence(
            "Principal Infrastructure Engineer",
            "Headquarters: Türkiye, Remote About Sezzle: With a mission "
            "to financially empower the next generation, Sezzle is "
            "revolutionizing the shopping experience beyond payments.",
        )
        self.assertEqual(category, DEVOPS)

    def test_enterprise_platform_engineer_is_devops(self):
        category, _ = normalizer.classify_with_confidence(
            "Enterprise Platform Engineer, EMEA",
            "Headquarters: Remote - UK About the Role As an Engineer, "
            "Enterprise Platforms, you will be a hands-on owner of the "
            "collaboration tools our employees use all day.",
        )
        self.assertEqual(category, DEVOPS)

    def test_client_platform_engineer_stays_cyber(self):
        # "enterprise platform engineer" is deliberately specific:
        # bare "platform engineer" would flip this endpoint-support
        # role from Cybersecurity & Networking to DevOps.
        category, _ = normalizer.classify_with_confidence(
            "IT Systems Engineer, Client Platform Engineer, ChromeOS", ""
        )
        self.assertEqual(category, CYBER)

    def test_forward_deployed_engineer_is_software(self):
        category, _ = normalizer.classify_with_confidence(
            "Associate Forward Deployed Engineer (FDE)",
            "Headquarters: Remote - Brazil; Sao Paulo, Brazil As an "
            "Associate Forward Deployed Engineer (FDE) at Databricks, "
            "you'll be in a hands-on, customer-facing role for builders.",
        )
        self.assertEqual(category, SOFTWARE)

    def test_solutions_developer_is_software_and_is_it(self):
        # Was is_it=False before the fix (the "solutions" guard
        # fired and nothing else matched), so a re-scrape would
        # have skipped this live developer role.
        title = "Junior Solutions Developer"
        description = (
            "Jr Solutions Developer - Remote (LATAM) Location: Remote "
            "(LATAM), with daily overlap with the team's working hours "
            "Type: Full-Time Contractor"
        )
        self.assertTrue(normalizer.is_it_job(title, description))
        category, _ = normalizer.classify_with_confidence(title, description)
        self.assertEqual(category, SOFTWARE)

    def test_resident_solution_architect_is_software(self):
        category, _ = normalizer.classify_with_confidence(
            "Resident Solution Architect",
            "Headquarters: Remote, Colorado, United States, AMER From "
            "Fivetran's founding until now, our mission has remained "
            "the same: to make access to data as simple and reliable "
            "as electric.",
        )
        self.assertEqual(category, SOFTWARE)

    def test_implementation_engineer_is_software(self):
        category, _ = normalizer.classify_with_confidence(
            "Implementation Engineer",
            "Headquarters: Remote, US Keeper is hiring a driven, "
            "Implementation Engineer to join our B2B Support team. "
            "This is a 100% remote position from select locations.",
        )
        self.assertEqual(category, SOFTWARE)

    def test_implementation_specialist_stays_other(self):
        # Only the Engineer form was added: the Specialist form is
        # a support/onboarding title, not an engineering role.
        category, _ = normalizer.classify_with_confidence(
            "Implementation Specialist",
            "Headquarters: Remote, US Keeper is hiring a driven "
            "Implementation Specialist to join our B2B Support team.",
        )
        self.assertEqual(category, OTHER)

    def test_cybersecurity_risk_manager_is_cyber(self):
        category, _ = normalizer.classify_with_confidence(
            "Manager, CyberSecurity Risk Management",
            "Headquarters: Remote About the team: The Information "
            "Security organization advances the overall state of "
            "security at Rubrik through critical initiatives.",
        )
        self.assertEqual(category, CYBER)

    def test_website_designer_is_uiux(self):
        category, _ = normalizer.classify_with_confidence(
            "Website Designer",
            "We are looking for a Website Designer to create engaging "
            "website layouts and user interfaces.",
        )
        self.assertEqual(category, UIUX)

    def test_rpg_as400_developer_is_software_and_is_it(self):
        # Was is_it=False before the fix: neither RPG nor AS400
        # appeared in any phrase or stack list.
        title = "1775 RPG/AS400 & JD Edwards EnterpriseOne Developer"
        description = (
            "This is a remote position. We are looking for a "
            "professional with hands-on experience developing in "
            "RPG/RPGLE on IBM AS400/iSeries, as well as proven "
            "experience with JD Edwards EnterpriseOne."
        )
        self.assertTrue(normalizer.is_it_job(title, description))
        category, _ = normalizer.classify_with_confidence(title, description)
        self.assertEqual(category, SOFTWARE)

    def test_computer_operator_is_it_other(self):
        # Mero Rojgari bundles, live 2026-12-07: "Computer Operator,
        # Office Helper" and bundles containing "Assistant Computer
        # Operator". Computer Operator is a standard Nepali IT role.
        self.assertTrue(
            normalizer.is_it_job(
                "Computer Operator, Office Helper",
                "Computer Operator and Office Helper needed for data "
                "entry and computer operations.",
            )
        )
        category, _ = normalizer.classify_with_confidence(
            "Computer Operator, Office Helper", ""
        )
        self.assertEqual(category, OTHER)

    def test_it_technician_is_it_other(self):
        self.assertTrue(
            normalizer.is_it_job(
                "Medical Officer, Staff Nurse, IT Technician",
                "IT Technician to install and maintain computer hardware "
                "and hospital systems.",
            )
        )

    def test_mis_officer_is_it_other(self):
        # SathiJob, live 2026-12-07, deadline 2026-12-22.
        self.assertTrue(
            normalizer.is_it_job(
                "MIS Officer",
                "We are looking for a detail-oriented and analytical "
                "MIS Officer to support the MIS and Operations "
                "Department through sales reporting, data analysis, "
                "distributor monitoring, and operational record "
                "management.",
            )
        )

    def test_functional_consultant_is_it_other(self):
        # SathiJob, live 2026-12-07, deadline 2026-12-25: ERP
        # implementation work, not a business consultant.
        self.assertTrue(
            normalizer.is_it_job(
                "Functional Consultant",
                "We are looking for a motivated and analytical "
                "Functional Consultant to support the implementation "
                "and delivery of ERP and business software solutions. "
                "The role involves understanding client requirements "
                "and business processes, configuring and testing "
                "software.",
            )
        )

    def test_erp_support_executive_is_it_other(self):
        # SathiJob, live 2026-12-07, deadline 2026-12-25.
        self.assertTrue(
            normalizer.is_it_job(
                "Support Executive – ERP Implementation & Support",
                "We are looking for motivated and enthusiastic "
                "individuals to join the ERP Implementation & Support "
                "team. The selected candidate will assist clients in "
                "using ERP and other business software, troubleshoot "
                "functional issues.",
            )
        )

    def test_chief_technology_officer_is_it_other(self):
        # SathiJob, live 2026-12-07, deadline 2026-12-19. IT
        # leadership: counts as IT, but no management category
        # exists, so it stays in Other IT Roles.
        self.assertTrue(
            normalizer.is_it_job(
                "Chief Technology Officer",
                "We are looking for an experienced and technically "
                "strong Chief Technology Officer (CTO) to join an "
                "early-stage technology startup in a co-founding role. "
                "The ideal candidate will take ownership of the "
                "company's technology platform, lead engineering "
                "operations.",
            )
        )

    def test_head_of_technology_is_it_other(self):
        self.assertTrue(
            normalizer.is_it_job(
                "Head of Technology",
                "Headquarters: New York City We are hiring a Head of "
                "Technology for the garden3d creative collective, to "
                "lead engineering at Sanctuary Computer.",
            )
        )

    def test_medical_application_specialist_is_not_it(self):
        # Mero Rojgari, live 2026-12-07: the title alone is
        # ambiguous, but the description shows a medical-equipment
        # role (B.Sc. MIT, medical field) — not a software role.
        # This test pins the decision so a future phrase cannot
        # admit it.
        self.assertFalse(
            normalizer.is_it_job(
                "Application Specialist",
                "Application Specialist – 1 Personnel (Kathmandu, "
                "Bharatpur, and Biratnagar) Educational Qualification: "
                "B.Sc. MIT or Equivalent Experience: Minimum 1-2 years "
                "in the medical field.",
            )
        )


class CategoryApiFilterTests(TestCase):
    """?category=<exact new name> filters; unknown names still 400."""

    @classmethod
    def setUpTestData(cls):
        def job(title, category, job_id):
            return Job.objects.create(
                title=title,
                company_name="Example Tech",
                job_category=category,
                source_name="Himalayas",
                source_job_id=job_id,
                original_job_url=f"https://example.com/jobs/{job_id}",
            )

        cls.mobile = job("Flutter Developer", MOBILE, "cat-1")
        cls.qa = job("QA Intern", QA, "cat-2")
        cls.ai = job("Machine Learning Engineer", AI_DATA, "cat-3")
        cls.web = job("React Developer", WEB, "cat-4")
        cls.other = job("SEO Specialist", OTHER, "cat-5")

    def setUp(self):
        self.client = APIClient()

    def _ids(self, response):
        return [row["id"] for row in response.json()["results"]]

    def test_filter_mobile(self):
        response = self.client.get(
            "/api/jobs/", {"category": "Mobile App Development"}
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(self._ids(response), [self.mobile.id])

    def test_filter_qa(self):
        response = self.client.get("/api/jobs/", {"category": "QA & Testing"})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(self._ids(response), [self.qa.id])

    def test_filter_ai_data(self):
        response = self.client.get("/api/jobs/", {"category": "AI & Data"})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(self._ids(response), [self.ai.id])

    def test_filter_web(self):
        response = self.client.get("/api/jobs/", {"category": "Web Development"})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(self._ids(response), [self.web.id])

    def test_old_category_values_are_400(self):
        for old in (
            "Data & Analytics",
            "AI & Machine Learning",
            "DevOps & Cloud Computing",
            "Quality Assurance (QA) & Testing",
            "Networking & IT Support",
            "UI/UX & Product Design",
            "Game Development",
            "Python and Backend",
            "Nope",
        ):
            with self.subTest(old=old):
                self.assertEqual(
                    self.client.get("/api/jobs/", {"category": old}).status_code,
                    400,
                )

    def test_combined_category_location_work_mode_filter(self):
        # A Web job in Kathmandu, Remote: the combined filter used
        # by the verification step returns only matching jobs.
        web_remote = Job.objects.create(
            title="React Developer",
            company_name="Example Tech",
            job_category=WEB,
            location="Kathmandu",
            work_arrangement="Remote",
            source_name="Himalayas",
            source_job_id="cat-6",
            original_job_url="https://example.com/jobs/cat-6",
        )
        response = self.client.get(
            "/api/jobs/",
            {
                "category": "Web Development",
                "location": "Kathmandu",
                "work_arrangement": "Remote",
            },
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(self._ids(response), [web_remote.id])
