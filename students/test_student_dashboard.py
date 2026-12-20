from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.test import TestCase
from django.urls import reverse

from .models import (
    Assessment,
    AssessmentLearningOutcome,
    Course,
    Enrollment,
    Grade,
    LearningOutcome,
    LearningOutcomeProgramOutcome,
    ProgramOutcome,
    Student,
)
from .services import get_combined_po_profile


User = get_user_model()


class StudentDashboardChartTests(TestCase):

    @classmethod
    def setUpTestData(cls):
        role_names = [
            "Admin",
            "Instructor",
            "Student",
            "Department Head",
            "Viewer",
        ]
        cls.groups = {
            name: Group.objects.get_or_create(name=name)[0]
            for name in role_names
        }

        cls.admin_user = User.objects.create_user(
            username="sd_admin",
            password="testpass123"
        )
        cls.instructor_user = User.objects.create_user(
            username="sd_instructor",
            password="testpass123"
        )
        cls.department_head_user = User.objects.create_user(
            username="sd_department_head",
            password="testpass123"
        )
        cls.viewer_user = User.objects.create_user(
            username="sd_viewer",
            password="testpass123"
        )
        cls.student_user = User.objects.create_user(
            username="sd_student",
            password="testpass123"
        )
        cls.other_student_user = User.objects.create_user(
            username="sd_other_student",
            password="testpass123"
        )
        cls.unlinked_student_user = User.objects.create_user(
            username="sd_unlinked_student",
            password="testpass123"
        )

        cls.admin_user.groups.add(cls.groups["Admin"])
        cls.instructor_user.groups.add(cls.groups["Instructor"])
        cls.department_head_user.groups.add(cls.groups["Department Head"])
        cls.viewer_user.groups.add(cls.groups["Viewer"])
        cls.student_user.groups.add(cls.groups["Student"])
        cls.other_student_user.groups.add(cls.groups["Student"])
        cls.unlinked_student_user.groups.add(cls.groups["Student"])

        cls.student = Student.objects.create(
            user=cls.student_user,
            student_number="SD1001",
            first_name="Ada",
            last_name="Yilmaz",
            email="ada.sd@example.com"
        )
        cls.other_student = Student.objects.create(
            user=cls.other_student_user,
            student_number="SD1002",
            first_name="Can",
            last_name="Demir",
            email="can.sd@example.com"
        )

        cls.course = Course.objects.create(
            course_code="SD101",
            course_name="Dashboard Course",
            semester="Fall"
        )
        cls.course.instructors.add(cls.instructor_user)

        cls.po1 = ProgramOutcome.objects.create(
            code=1,
            description="Engineering knowledge"
        )
        cls.po2 = ProgramOutcome.objects.create(
            code=2,
            description="Problem analysis"
        )
        cls.unmapped_po = ProgramOutcome.objects.create(
            code=3,
            description="Unmapped outcome"
        )

        lo = LearningOutcome.objects.create(
            course=cls.course,
            code="LO1",
            description="Dashboard LO"
        )
        LearningOutcomeProgramOutcome.objects.create(
            learning_outcome=lo,
            program_outcome=cls.po1,
            weight=3
        )
        LearningOutcomeProgramOutcome.objects.create(
            learning_outcome=lo,
            program_outcome=cls.po2,
            weight=2
        )

        enrollment = Enrollment.objects.create(
            student=cls.student,
            course=cls.course
        )
        other_enrollment = Enrollment.objects.create(
            student=cls.other_student,
            course=cls.course
        )
        assessment = Assessment.objects.create(
            course=cls.course,
            name="Final",
            weight=100
        )
        AssessmentLearningOutcome.objects.create(
            assessment=assessment,
            learning_outcome=lo,
            weight=1
        )
        Grade.objects.create(
            enrollment=enrollment,
            assessment=assessment,
            score=80
        )
        Grade.objects.create(
            enrollment=other_enrollment,
            assessment=assessment,
            score=35
        )

    def _scores_by_code(self, response):
        return {
            item["outcome"].code: item["score"]
            for item in response.context["po_results"]
        }

    def test_student_chart_matches_combined_po_profile_scores(self):
        self.client.force_login(self.student_user)

        response = self.client.get(reverse("dashboard"))
        expected = {
            item["outcome"].code: item["score"]
            for item in get_combined_po_profile(self.student)
        }

        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.context["show_student_po_chart"])
        self.assertEqual(self._scores_by_code(response), expected)
        self.assertEqual(expected[1], 80.0)
        self.assertEqual(expected[2], 80.0)
        self.assertContains(response, "My Program Outcome Performance")
        self.assertContains(response, "PO1")
        self.assertContains(response, "80.0")
        self.assertContains(response, 'data-bar-width="80.0"')
        self.assertContains(response, reverse("combined_po_profile"))
        self.assertContains(response, "Academic Performance")
        self.assertContains(
            response,
            "Your combined Program Outcome scores are displayed on this dashboard."
        )
        self.assertContains(
            response,
            "Open the reports for detailed LO and PO results."
        )
        self.assertNotContains(response, "Recorded activity")
        self.assertNotContains(response, "System volume")
        self.assertNotContains(
            response,
            "This dashboard only shows recorded record counts."
        )

    def test_student_dashboard_lists_unmeasured_outcomes_as_na(self):
        self.client.force_login(self.student_user)

        response = self.client.get(reverse("dashboard"))
        scores = self._scores_by_code(response)

        self.assertEqual(
            [item["outcome"].code for item in response.context["po_results"]],
            [1, 2, 3]
        )
        self.assertIsNone(scores[3])
        self.assertContains(response, "N/A")
        self.assertContains(response, "PO3")
        self.assertNotContains(response, "Recorded activity")

    def test_valid_zero_scores_are_preserved(self):
        Grade.objects.filter(
            enrollment__student=self.student
        ).update(score=0)

        self.client.force_login(self.student_user)
        response = self.client.get(reverse("dashboard"))
        scores = self._scores_by_code(response)

        self.assertEqual(scores[1], 0.0)
        self.assertEqual(scores[2], 0.0)
        self.assertIsNotNone(scores[1])
        self.assertContains(response, "0.0")
        self.assertContains(response, 'data-bar-width="0.0"')
        self.assertContains(response, "N/A")

    def test_student_cannot_see_another_students_scores(self):
        self.client.force_login(self.student_user)

        response = self.client.get(reverse("dashboard"))
        scores = self._scores_by_code(response)

        self.assertEqual(scores[1], 80.0)
        self.assertNotEqual(scores[1], 35.0)
        self.assertNotContains(response, "35.0")
        self.assertEqual(response.context["student_profile"], self.student)

        tampered = self.client.get(
            reverse("dashboard"),
            {"student": self.other_student.pk}
        )
        self.assertEqual(tampered.status_code, 200)
        self.assertEqual(self._scores_by_code(tampered)[1], 80.0)
        self.assertEqual(tampered.context["student_profile"], self.student)
        self.assertNotContains(tampered, "35.0")

    def test_unlinked_student_sees_configured_outcomes_without_other_scores(self):
        self.client.force_login(self.unlinked_student_user)

        response = self.client.get(reverse("dashboard"))
        scores = self._scores_by_code(response)

        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.context["show_student_po_chart"])
        self.assertIsNone(response.context["student_profile"])
        self.assertEqual(scores, {1: None, 2: None, 3: None})
        self.assertContains(response, "My Program Outcome Performance")
        self.assertContains(response, "N/A")
        self.assertNotContains(response, "80.0")
        self.assertNotContains(response, "35.0")
        self.assertNotContains(response, "View Combined PO Profile")

    def test_recorded_activity_chart_is_preserved_for_other_roles(self):
        for user in (
            self.admin_user,
            self.instructor_user,
            self.department_head_user,
            self.viewer_user,
        ):
            with self.subTest(username=user.username):
                self.client.force_login(user)
                response = self.client.get(reverse("dashboard"))

                self.assertEqual(response.status_code, 200)
                self.assertFalse(
                    response.context.get("show_student_po_chart", False)
                )
                self.assertNotIn("po_results", response.context)
                self.assertContains(response, "Recorded activity")
                self.assertContains(response, "Counts from the current database")
                self.assertContains(response, "System volume")
                self.assertContains(
                    response,
                    "This dashboard only shows recorded record counts."
                )
                self.assertNotContains(
                    response,
                    "My Program Outcome Performance"
                )
                self.assertNotContains(response, "Academic Performance")
                self.assertNotContains(
                    response,
                    "Your combined Program Outcome scores are displayed on this dashboard."
                )

    def test_existing_dashboard_counts_remain_available(self):
        self.client.force_login(self.admin_user)
        admin_page = self.client.get(reverse("dashboard"))
        self.assertEqual(admin_page.status_code, 200)
        self.assertEqual(admin_page.context["student_count"], 2)
        self.assertEqual(admin_page.context["course_count"], 1)
        self.assertContains(admin_page, "Academic Overview")
        self.assertContains(admin_page, "System Overview")

        self.client.force_login(self.student_user)
        student_page = self.client.get(reverse("dashboard"))
        self.assertEqual(student_page.status_code, 200)
        self.assertEqual(student_page.context["student_count"], 1)
        self.assertEqual(student_page.context["course_count"], 1)
        self.assertContains(student_page, "Academic Overview")
        self.assertContains(student_page, "Total Students")
