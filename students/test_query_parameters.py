from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.test import TestCase
from django.urls import reverse

from .models import Assessment, Course, Enrollment, Student


User = get_user_model()


class QueryParameterValidationTests(TestCase):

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
            username="qp_admin",
            password="testpass123"
        )
        cls.instructor_user = User.objects.create_user(
            username="qp_instructor",
            password="testpass123"
        )
        cls.student_user = User.objects.create_user(
            username="qp_student",
            password="testpass123"
        )
        cls.admin_user.groups.add(cls.groups["Admin"])
        cls.instructor_user.groups.add(cls.groups["Instructor"])
        cls.student_user.groups.add(cls.groups["Student"])

        cls.student = Student.objects.create(
            user=cls.student_user,
            student_number="QP1001",
            first_name="Query",
            last_name="Student",
            email="qp.student@example.com"
        )
        cls.other_student = Student.objects.create(
            student_number="QP1002",
            first_name="Other",
            last_name="Student",
            email="qp.other@example.com"
        )
        cls.course = Course.objects.create(
            course_code="QP101",
            course_name="Query Course",
            semester="Fall"
        )
        cls.course.instructors.add(cls.instructor_user)
        cls.enrollment = Enrollment.objects.create(
            student=cls.student,
            course=cls.course
        )
        Assessment.objects.create(
            course=cls.course,
            name="Midterm",
            weight=100
        )

    def test_malformed_ids_do_not_cause_server_errors(self):
        self.client.force_login(self.admin_user)
        cases = [
            ("combined_po_profile", {"student": "abc"}),
            ("combined_po_profile", {"student": "1.5"}),
            ("course_po_report", {"course": "abc"}),
            ("course_po_report", {"course": "1.5"}),
            ("performance_results", {"enrollment": "abc"}),
            ("performance_results", {"enrollment": "1.5"}),
        ]

        for url_name, params in cases:
            with self.subTest(url_name=url_name, params=params):
                response = self.client.get(reverse(url_name), params)
                self.assertEqual(response.status_code, 404)

    def test_negative_zero_oversized_and_missing_ids_return_not_found(self):
        self.client.force_login(self.admin_user)
        invalid_ids = ["-1", "0", "999999", "1" * 40, str(2**63)]
        cases = [
            ("combined_po_profile", "student"),
            ("course_po_report", "course"),
            ("performance_results", "enrollment"),
        ]

        for url_name, param_name in cases:
            for value in invalid_ids:
                with self.subTest(url_name=url_name, value=value):
                    response = self.client.get(
                        reverse(url_name),
                        {param_name: value}
                    )
                    self.assertEqual(response.status_code, 404)

    def test_valid_ids_still_render_reports(self):
        self.client.force_login(self.admin_user)

        profile = self.client.get(
            reverse("combined_po_profile"),
            {"student": self.student.pk}
        )
        report = self.client.get(
            reverse("course_po_report"),
            {"course": self.course.pk}
        )
        performance = self.client.get(
            reverse("performance_results"),
            {"enrollment": self.enrollment.pk}
        )

        self.assertEqual(profile.status_code, 200)
        self.assertEqual(report.status_code, 200)
        self.assertEqual(performance.status_code, 200)
        self.assertEqual(profile.context["selected_student"], self.student)
        self.assertEqual(report.context["selected_course"], self.course)
        self.assertEqual(
            performance.context["selected_enrollment"],
            self.enrollment
        )

    def test_student_cannot_open_another_profile_with_invalid_or_foreign_ids(self):
        self.client.force_login(self.student_user)

        foreign = self.client.get(
            reverse("combined_po_profile"),
            {"student": self.other_student.pk}
        )
        malformed = self.client.get(
            reverse("combined_po_profile"),
            {"student": "abc"}
        )
        own = self.client.get(reverse("combined_po_profile"))

        self.assertEqual(foreign.status_code, 403)
        self.assertEqual(malformed.status_code, 403)
        self.assertEqual(own.status_code, 200)
        self.assertEqual(own.context["selected_student"], self.student)

    def test_instructor_invalid_ids_do_not_bypass_course_isolation(self):
        other_course = Course.objects.create(
            course_code="QP202",
            course_name="Other Course",
            semester="Spring"
        )
        other_enrollment = Enrollment.objects.create(
            student=self.other_student,
            course=other_course
        )
        self.client.force_login(self.instructor_user)

        malformed_course = self.client.get(
            reverse("course_po_report"),
            {"course": "abc"}
        )
        foreign_course = self.client.get(
            reverse("course_po_report"),
            {"course": other_course.pk}
        )
        malformed_enrollment = self.client.get(
            reverse("performance_results"),
            {"enrollment": "abc"}
        )
        foreign_enrollment = self.client.get(
            reverse("performance_results"),
            {"enrollment": other_enrollment.pk}
        )
        own_course = self.client.get(
            reverse("course_po_report"),
            {"course": self.course.pk}
        )

        self.assertEqual(malformed_course.status_code, 404)
        self.assertEqual(foreign_course.status_code, 404)
        self.assertEqual(malformed_enrollment.status_code, 404)
        self.assertEqual(foreign_enrollment.status_code, 404)
        self.assertEqual(own_course.status_code, 200)
