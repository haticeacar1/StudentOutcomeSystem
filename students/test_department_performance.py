from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.db import connection
from django.test import TestCase
from django.test.utils import CaptureQueriesContext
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
from .services import (
    get_combined_po_profile,
    get_department_performance_dashboard,
)


User = get_user_model()


def refresh_course_po_report():
    if connection.vendor != "postgresql":
        return

    with connection.cursor() as cursor:
        cursor.execute("REFRESH MATERIALIZED VIEW course_po_report_mv")


class DepartmentPerformanceCalculationTests(TestCase):

    def setUp(self):
        self.student_a = Student.objects.create(
            student_number="DPD1001",
            first_name="Ada",
            last_name="Yilmaz",
            email="ada.dpd@example.com"
        )
        self.student_b = Student.objects.create(
            student_number="DPD1002",
            first_name="Can",
            last_name="Demir",
            email="can.dpd@example.com"
        )
        self.student_unmeasured = Student.objects.create(
            student_number="DPD1003",
            first_name="Ece",
            last_name="Kaya",
            email="ece.dpd@example.com"
        )

        self.course = Course.objects.create(
            course_code="DPD101",
            course_name="Department Course",
            semester="Fall"
        )

        self.po1 = ProgramOutcome.objects.create(
            code=1,
            description="Engineering knowledge"
        )
        self.po2 = ProgramOutcome.objects.create(
            code=2,
            description="Problem analysis"
        )
        self.unmapped_po = ProgramOutcome.objects.create(
            code=3,
            description="Unmapped outcome"
        )

        self.lo = LearningOutcome.objects.create(
            course=self.course,
            code="LO1",
            description="Course outcome"
        )
        LearningOutcomeProgramOutcome.objects.create(
            learning_outcome=self.lo,
            program_outcome=self.po1,
            weight=3
        )
        LearningOutcomeProgramOutcome.objects.create(
            learning_outcome=self.lo,
            program_outcome=self.po2,
            weight=2
        )

        self.enrollment_a = Enrollment.objects.create(
            student=self.student_a,
            course=self.course
        )
        self.enrollment_b = Enrollment.objects.create(
            student=self.student_b,
            course=self.course
        )

        self.assessment = Assessment.objects.create(
            course=self.course,
            name="Final",
            weight=100
        )
        AssessmentLearningOutcome.objects.create(
            assessment=self.assessment,
            learning_outcome=self.lo,
            weight=1
        )

        Grade.objects.create(
            enrollment=self.enrollment_a,
            assessment=self.assessment,
            score=80
        )
        Grade.objects.create(
            enrollment=self.enrollment_b,
            assessment=self.assessment,
            score=60
        )

    def _results_by_code(self, dashboard):
        return {
            item["outcome"].code: item
            for item in dashboard["po_results"]
        }

    def test_department_po_average_uses_equal_weight_per_student(self):
        dashboard = get_department_performance_dashboard()
        results = self._results_by_code(dashboard)

        # Combined scores: student A = 80, student B = 60.
        # Equal-weight department average: (80 + 60) / 2 = 70.0
        self.assertEqual(results[1]["average_score"], 70.0)
        self.assertEqual(results[1]["contributing_students"], 2)
        self.assertEqual(results[2]["average_score"], 70.0)
        self.assertEqual(results[2]["contributing_students"], 2)

        profile_a = {
            item["outcome"].code: item["score"]
            for item in get_combined_po_profile(self.student_a)
        }
        profile_b = {
            item["outcome"].code: item["score"]
            for item in get_combined_po_profile(self.student_b)
        }
        self.assertEqual(profile_a[1], 80.0)
        self.assertEqual(profile_b[1], 60.0)

    def test_overall_department_average_uses_measured_po_averages(self):
        dashboard = get_department_performance_dashboard()

        # PO1 and PO2 are both 70.0; PO3 is unmeasured and excluded.
        self.assertEqual(dashboard["overall_average"], 70.0)
        self.assertEqual(dashboard["measured_po_count"], 2)
        self.assertEqual(dashboard["students_with_measured_results"], 2)
        self.assertEqual(dashboard["student_count"], 3)
        self.assertEqual(dashboard["course_count"], 1)
        self.assertEqual(dashboard["po_count"], 3)

    def test_missing_scores_are_excluded_from_department_averages(self):
        Grade.objects.filter(enrollment=self.enrollment_b).delete()

        dashboard = get_department_performance_dashboard()
        results = self._results_by_code(dashboard)

        self.assertEqual(results[1]["average_score"], 80.0)
        self.assertEqual(results[1]["contributing_students"], 1)
        self.assertEqual(results[2]["average_score"], 80.0)
        self.assertEqual(dashboard["overall_average"], 80.0)
        self.assertEqual(dashboard["students_with_measured_results"], 1)
        self.assertIsNone(results[3]["average_score"])
        self.assertEqual(results[3]["contributing_students"], 0)

    def test_valid_zero_scores_are_included(self):
        Grade.objects.filter(enrollment=self.enrollment_b).update(score=0)

        dashboard = get_department_performance_dashboard()
        results = self._results_by_code(dashboard)

        # (80 + 0) / 2 = 40.0. Zero is measured, not missing.
        self.assertEqual(results[1]["average_score"], 40.0)
        self.assertEqual(results[1]["contributing_students"], 2)
        self.assertEqual(results[2]["average_score"], 40.0)
        self.assertEqual(dashboard["overall_average"], 40.0)
        self.assertEqual(dashboard["students_with_measured_results"], 2)
        self.assertIsNotNone(results[1]["average_score"])

    def test_unmeasured_outcomes_are_none_not_zero(self):
        dashboard = get_department_performance_dashboard()
        results = self._results_by_code(dashboard)

        self.assertIsNone(results[3]["average_score"])
        self.assertNotEqual(results[3]["average_score"], 0)
        self.assertEqual(
            dashboard["highest_outcomes"][0]["outcome"].code,
            1
        )
        self.assertEqual(
            dashboard["lowest_outcomes"][0]["outcome"].code,
            1
        )

    def test_highest_and_lowest_measured_outcomes(self):
        lo2 = LearningOutcome.objects.create(
            course=self.course,
            code="LO2",
            description="Second outcome"
        )
        LearningOutcomeProgramOutcome.objects.filter(
            learning_outcome=self.lo,
            program_outcome=self.po2
        ).delete()
        LearningOutcomeProgramOutcome.objects.create(
            learning_outcome=lo2,
            program_outcome=self.po2,
            weight=2
        )

        quiz = Assessment.objects.create(
            course=self.course,
            name="Quiz",
            weight=40
        )
        AssessmentLearningOutcome.objects.create(
            assessment=quiz,
            learning_outcome=lo2,
            weight=1
        )
        Grade.objects.create(
            enrollment=self.enrollment_a,
            assessment=quiz,
            score=40
        )
        Grade.objects.create(
            enrollment=self.enrollment_b,
            assessment=quiz,
            score=20
        )

        dashboard = get_department_performance_dashboard()
        results = self._results_by_code(dashboard)

        # PO1 uses the original final: (80 + 60) / 2 = 70.0
        # PO2 uses the quiz: (40 + 20) / 2 = 30.0
        self.assertEqual(results[1]["average_score"], 70.0)
        self.assertEqual(results[2]["average_score"], 30.0)
        self.assertEqual(
            [item["outcome"].code for item in dashboard["highest_outcomes"]],
            [1]
        )
        self.assertEqual(
            [item["outcome"].code for item in dashboard["lowest_outcomes"]],
            [2]
        )
        self.assertEqual(dashboard["overall_average"], 50.0)

    def test_query_count_does_not_grow_with_student_count(self):
        with CaptureQueriesContext(connection) as first:
            get_department_performance_dashboard()

        for index in range(8):
            student = Student.objects.create(
                student_number=f"DPD20{index:02d}",
                first_name="Extra",
                last_name=f"Student{index}",
                email=f"extra.dpd{index}@example.com"
            )
            enrollment = Enrollment.objects.create(
                student=student,
                course=self.course
            )
            Grade.objects.create(
                enrollment=enrollment,
                assessment=self.assessment,
                score=75
            )

        with CaptureQueriesContext(connection) as second:
            dashboard = get_department_performance_dashboard()

        self.assertEqual(dashboard["student_count"], 11)
        self.assertEqual(len(first), len(second))

    def test_course_comparison_uses_course_po_averages(self):
        refresh_course_po_report()
        dashboard = get_department_performance_dashboard()

        self.assertEqual(len(dashboard["course_comparison"]), 1)
        row = dashboard["course_comparison"][0]
        self.assertEqual(row["course"], self.course)
        self.assertEqual(row["enrollment_count"], 2)
        self.assertEqual(row["average_score"], 70.0)
        self.assertEqual(row["measured_po_count"], 2)


class EmptyDepartmentPerformanceTests(TestCase):

    def test_empty_dataset_returns_counts_and_unmeasured_averages(self):
        dashboard = get_department_performance_dashboard()

        self.assertEqual(dashboard["student_count"], 0)
        self.assertEqual(dashboard["course_count"], 0)
        self.assertEqual(dashboard["po_count"], 0)
        self.assertEqual(dashboard["students_with_measured_results"], 0)
        self.assertIsNone(dashboard["overall_average"])
        self.assertEqual(dashboard["po_results"], [])
        self.assertEqual(dashboard["highest_outcomes"], [])
        self.assertEqual(dashboard["lowest_outcomes"], [])
        self.assertEqual(dashboard["course_comparison"], [])
        self.assertFalse(dashboard["has_measured_results"])

    def test_students_and_outcomes_without_grades_are_unmeasured(self):
        Student.objects.create(
            student_number="DPD3001",
            first_name="Empty",
            last_name="Student",
            email="empty.dpd@example.com"
        )
        Course.objects.create(
            course_code="DPD301",
            course_name="Empty Course",
            semester="Spring"
        )
        ProgramOutcome.objects.create(
            code=1,
            description="Engineering knowledge"
        )

        dashboard = get_department_performance_dashboard()

        self.assertEqual(dashboard["student_count"], 1)
        self.assertEqual(dashboard["course_count"], 1)
        self.assertEqual(dashboard["po_count"], 1)
        self.assertEqual(dashboard["students_with_measured_results"], 0)
        self.assertIsNone(dashboard["overall_average"])
        self.assertIsNone(dashboard["po_results"][0]["average_score"])
        self.assertEqual(dashboard["po_results"][0]["contributing_students"], 0)
        self.assertFalse(dashboard["has_measured_results"])


class DepartmentPerformanceAccessTests(TestCase):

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
            username="dpd_admin",
            password="testpass123"
        )
        cls.department_head_user = User.objects.create_user(
            username="dpd_department_head",
            password="testpass123"
        )
        cls.instructor_user = User.objects.create_user(
            username="dpd_instructor",
            password="testpass123"
        )
        cls.student_user = User.objects.create_user(
            username="dpd_student",
            password="testpass123"
        )
        cls.viewer_user = User.objects.create_user(
            username="dpd_viewer",
            password="testpass123"
        )

        cls.admin_user.groups.add(cls.groups["Admin"])
        cls.department_head_user.groups.add(cls.groups["Department Head"])
        cls.instructor_user.groups.add(cls.groups["Instructor"])
        cls.student_user.groups.add(cls.groups["Student"])
        cls.viewer_user.groups.add(cls.groups["Viewer"])

        cls.student = Student.objects.create(
            user=cls.student_user,
            student_number="DPD4001",
            first_name="Ada",
            last_name="Yilmaz",
            email="ada.dpd.access@example.com"
        )
        course = Course.objects.create(
            course_code="DPD401",
            course_name="Access Course",
            semester="Fall"
        )
        po = ProgramOutcome.objects.create(
            code=1,
            description="Engineering knowledge"
        )
        unmapped = ProgramOutcome.objects.create(
            code=2,
            description="Unmapped outcome"
        )
        lo = LearningOutcome.objects.create(
            course=course,
            code="LO1",
            description="Access LO"
        )
        LearningOutcomeProgramOutcome.objects.create(
            learning_outcome=lo,
            program_outcome=po,
            weight=4
        )
        enrollment = Enrollment.objects.create(
            student=cls.student,
            course=course
        )
        assessment = Assessment.objects.create(
            course=course,
            name="Quiz",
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
            score=0
        )
        cls.course = course
        cls.po = po
        cls.unmapped = unmapped

    def test_admin_can_open_dashboard(self):
        self.client.force_login(self.admin_user)
        refresh_course_po_report()

        response = self.client.get(
            reverse("department_performance_dashboard")
        )

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Department Performance Dashboard")
        self.assertContains(response, "Aggregation methodology")
        self.assertContains(response, "0.0 / 100")
        self.assertContains(response, "N/A")
        self.assertEqual(response.context["overall_average"], 0.0)
        results = {
            item["outcome"].id: item["average_score"]
            for item in response.context["po_results"]
        }
        self.assertEqual(results[self.po.id], 0.0)
        self.assertIsNone(results[self.unmapped.id])

    def test_department_head_can_open_dashboard(self):
        self.client.force_login(self.department_head_user)

        response = self.client.get(
            reverse("department_performance_dashboard")
        )

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Department Performance Dashboard")
        self.assertContains(
            response,
            reverse("department_performance_dashboard")
        )

    def test_unauthorized_roles_receive_403_on_direct_url_access(self):
        for user in (
            self.student_user,
            self.instructor_user,
            self.viewer_user,
        ):
            with self.subTest(username=user.username):
                self.client.force_login(user)
                response = self.client.get(
                    reverse("department_performance_dashboard")
                )
                self.assertEqual(response.status_code, 403)

    def test_anonymous_user_is_redirected_to_login(self):
        response = self.client.get(
            reverse("department_performance_dashboard")
        )
        self.assertEqual(response.status_code, 302)
        self.assertIn(reverse("login"), response.url)

    def test_sidebar_link_is_role_aware(self):
        dashboard_url = reverse("department_performance_dashboard")

        self.client.force_login(self.admin_user)
        admin_page = self.client.get(reverse("dashboard"))
        self.assertContains(admin_page, dashboard_url)
        self.assertContains(admin_page, "Department Performance")

        self.client.force_login(self.department_head_user)
        head_page = self.client.get(reverse("dashboard"))
        self.assertContains(head_page, dashboard_url)

        for user in (
            self.student_user,
            self.instructor_user,
            self.viewer_user,
        ):
            with self.subTest(username=user.username):
                self.client.force_login(user)
                page = self.client.get(reverse("dashboard"))
                self.assertEqual(page.status_code, 200)
                self.assertNotContains(page, dashboard_url)
                self.assertNotContains(page, "Department Performance")

    def test_empty_dashboard_page_renders_for_authorized_user(self):
        Grade.objects.all().delete()
        Enrollment.objects.all().delete()
        Student.objects.all().delete()
        Course.objects.all().delete()
        ProgramOutcome.objects.all().delete()

        self.client.force_login(self.admin_user)
        response = self.client.get(
            reverse("department_performance_dashboard")
        )

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "No Program Outcomes found.")
        self.assertContains(response, "No courses found.")
        self.assertContains(response, "N/A")
        self.assertIsNone(response.context["overall_average"])

    def test_existing_pages_remain_available(self):
        self.client.force_login(self.admin_user)

        for url_name in (
            "dashboard",
            "student_list",
            "course_list",
            "program_outcome_list",
            "performance_results",
            "course_po_report",
            "combined_po_profile",
        ):
            with self.subTest(url_name=url_name):
                response = self.client.get(reverse(url_name))
                self.assertEqual(response.status_code, 200)

        self.client.force_login(self.student_user)
        student_profile = self.client.get(reverse("combined_po_profile"))
        self.assertEqual(student_profile.status_code, 200)
        self.assertContains(student_profile, "0.0 / 100")
