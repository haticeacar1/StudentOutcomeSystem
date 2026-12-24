from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.db import connection
from django.test import TestCase
from django.test.utils import CaptureQueriesContext
from django.urls import reverse

from .models import Assessment, Course, Enrollment, Grade, Student
from .services import (
    calculate_weighted_course_average,
    get_student_class_average_report,
)


User = get_user_model()


class StudentClassAverageTests(TestCase):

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
            username="ca_admin",
            password="testpass123"
        )
        cls.instructor_user = User.objects.create_user(
            username="ca_instructor",
            password="testpass123"
        )
        cls.department_head_user = User.objects.create_user(
            username="ca_department_head",
            password="testpass123"
        )
        cls.viewer_user = User.objects.create_user(
            username="ca_viewer",
            password="testpass123"
        )
        cls.student_user = User.objects.create_user(
            username="ca_student",
            password="testpass123"
        )
        cls.other_student_user = User.objects.create_user(
            username="ca_other_student",
            password="testpass123"
        )
        cls.unlinked_student_user = User.objects.create_user(
            username="ca_unlinked_student",
            password="testpass123"
        )
        cls.empty_student_user = User.objects.create_user(
            username="ca_empty_student",
            password="testpass123"
        )

        cls.admin_user.groups.add(cls.groups["Admin"])
        cls.instructor_user.groups.add(cls.groups["Instructor"])
        cls.department_head_user.groups.add(cls.groups["Department Head"])
        cls.viewer_user.groups.add(cls.groups["Viewer"])
        cls.student_user.groups.add(cls.groups["Student"])
        cls.other_student_user.groups.add(cls.groups["Student"])
        cls.unlinked_student_user.groups.add(cls.groups["Student"])
        cls.empty_student_user.groups.add(cls.groups["Student"])

        cls.student = Student.objects.create(
            user=cls.student_user,
            student_number="CA1001",
            first_name="Ada",
            last_name="Yilmaz",
            email="ada.ca@example.com"
        )
        cls.other_student = Student.objects.create(
            user=cls.other_student_user,
            student_number="CA1002",
            first_name="CanSecret",
            last_name="DemirSecret",
            email="can.ca@example.com"
        )
        cls.third_student = Student.objects.create(
            student_number="CA1003",
            first_name="EceSecret",
            last_name="KayaSecret",
            email="ece.ca@example.com"
        )
        cls.empty_student = Student.objects.create(
            user=cls.empty_student_user,
            student_number="CA1004",
            first_name="Empty",
            last_name="Student",
            email="empty.ca@example.com"
        )

        cls.course = Course.objects.create(
            course_code="CA101",
            course_name="Class Average Course",
            semester="Fall"
        )
        cls.other_course = Course.objects.create(
            course_code="CA202",
            course_name="Other Course",
            semester="Spring"
        )
        cls.empty_course = Course.objects.create(
            course_code="CA303",
            course_name="Empty Assessment Course",
            semester="Fall"
        )
        cls.course.instructors.add(cls.instructor_user)

        cls.enrollment = Enrollment.objects.create(
            student=cls.student,
            course=cls.course
        )
        cls.other_enrollment = Enrollment.objects.create(
            student=cls.other_student,
            course=cls.course
        )
        cls.third_enrollment = Enrollment.objects.create(
            student=cls.third_student,
            course=cls.course
        )
        cls.other_course_enrollment = Enrollment.objects.create(
            student=cls.other_student,
            course=cls.other_course
        )
        Enrollment.objects.create(
            student=cls.student,
            course=cls.empty_course
        )

        cls.midterm = Assessment.objects.create(
            course=cls.course,
            name="Midterm",
            weight=30
        )
        cls.project = Assessment.objects.create(
            course=cls.course,
            name="Project",
            weight=30
        )
        cls.final = Assessment.objects.create(
            course=cls.course,
            name="Final",
            weight=40
        )
        cls.other_assessment = Assessment.objects.create(
            course=cls.other_course,
            name="Final",
            weight=100
        )

        Grade.objects.create(
            enrollment=cls.enrollment,
            assessment=cls.midterm,
            score=80
        )
        Grade.objects.create(
            enrollment=cls.enrollment,
            assessment=cls.project,
            score=90
        )
        Grade.objects.create(
            enrollment=cls.enrollment,
            assessment=cls.final,
            score=70
        )
        Grade.objects.create(
            enrollment=cls.other_enrollment,
            assessment=cls.midterm,
            score=60
        )
        Grade.objects.create(
            enrollment=cls.other_enrollment,
            assessment=cls.project,
            score=50
        )
        Grade.objects.create(
            enrollment=cls.other_enrollment,
            assessment=cls.final,
            score=40
        )
        Grade.objects.create(
            enrollment=cls.third_enrollment,
            assessment=cls.midterm,
            score=100
        )
        Grade.objects.create(
            enrollment=cls.third_enrollment,
            assessment=cls.project,
            score=100
        )
        Grade.objects.create(
            enrollment=cls.third_enrollment,
            assessment=cls.final,
            score=100
        )
        Grade.objects.create(
            enrollment=cls.other_course_enrollment,
            assessment=cls.other_assessment,
            score=91.25
        )

    def _login_student(self):
        self.client.force_login(self.student_user)

    def test_weighted_course_average_uses_assessment_weights(self):
        assessments = [self.midterm, self.project, self.final]
        average, measured_weight, measured_count = (
            calculate_weighted_course_average(
                assessments,
                {
                    self.midterm.id: 80,
                    self.project.id: 90,
                    self.final.id: 70,
                }
            )
        )

        # 80*30 + 90*30 + 70*40 = 7900; 7900 / 100 = 79.00
        self.assertEqual(average, 79.0)
        self.assertEqual(measured_weight, 100)
        self.assertEqual(measured_count, 3)

    def test_class_course_average_uses_student_weighted_averages(self):
        report = get_student_class_average_report(self.student, self.course)

        # Student averages: 79.00, 49.00, 100.00
        # Class course average: (79 + 49 + 100) / 3 = 76.00
        self.assertEqual(report["student_average"], 79.0)
        self.assertEqual(report["class_course_average"], 76.0)
        self.assertEqual(report["course_difference"], 3.0)
        self.assertEqual(report["course_comparison"], "above")
        self.assertFalse(report["student_average_provisional"])
        self.assertFalse(report["class_course_average_provisional"])

        midterm_row = report["assessment_rows"][0]
        self.assertEqual(midterm_row["assessment"].name, "Midterm")
        self.assertEqual(midterm_row["student_score"], 80)
        self.assertEqual(midterm_row["class_average"], 80.0)
        self.assertEqual(midterm_row["difference"], 0.0)
        self.assertEqual(midterm_row["comparison"], "equal")

        project_row = report["assessment_rows"][1]
        self.assertEqual(project_row["class_average"], 80.0)
        self.assertEqual(project_row["difference"], 10.0)
        self.assertEqual(project_row["comparison"], "above")

        final_row = report["assessment_rows"][2]
        self.assertEqual(final_row["class_average"], 70.0)
        self.assertEqual(final_row["difference"], 0.0)

    def test_class_course_average_is_not_weighted_class_assessment_average(self):
        Grade.objects.filter(enrollment=self.enrollment).delete()
        Grade.objects.filter(enrollment=self.other_enrollment).delete()
        Grade.objects.filter(enrollment=self.third_enrollment).delete()

        Grade.objects.create(
            enrollment=self.enrollment,
            assessment=self.midterm,
            score=90
        )
        Grade.objects.create(
            enrollment=self.enrollment,
            assessment=self.final,
            score=60
        )
        Grade.objects.create(
            enrollment=self.other_enrollment,
            assessment=self.midterm,
            score=50
        )
        Grade.objects.create(
            enrollment=self.other_enrollment,
            assessment=self.project,
            score=80
        )

        report = get_student_class_average_report(self.student, self.course)

        # Student A: (90*30 + 60*40) / 70 = 72.86 provisional
        # Student B: (50*30 + 80*30) / 60 = 65.00 provisional
        # Mean of student weighted averages: 68.93
        # Weighted mean of class assessment averages would be 69.00
        self.assertEqual(report["student_average"], 72.86)
        self.assertEqual(report["class_course_average"], 68.93)
        self.assertNotEqual(report["class_course_average"], 69.0)
        self.assertTrue(report["student_average_provisional"])
        self.assertTrue(report["class_course_average_provisional"])

    def test_missing_grades_are_excluded_and_labeled_provisional(self):
        Grade.objects.filter(
            enrollment=self.enrollment,
            assessment=self.final
        ).delete()

        report = get_student_class_average_report(self.student, self.course)
        final_row = report["assessment_rows"][2]

        # Remaining weights 30 + 30 = 60; (80*30 + 90*30) / 60 = 85.00
        self.assertIsNone(final_row["student_score"])
        self.assertTrue(final_row["student_unmeasured"])
        self.assertEqual(final_row["class_average"], 70.0)
        self.assertTrue(final_row["class_provisional"])
        self.assertEqual(report["student_average"], 85.0)
        self.assertTrue(report["student_average_provisional"])
        self.assertTrue(report["class_course_average_provisional"])

        self._login_student()
        response = self.client.get(
            reverse("my_grades_class_average"),
            {"course": self.course.pk}
        )
        self.assertContains(response, "Provisional")
        self.assertContains(response, "Unmeasured")
        self.assertContains(response, "85.0")

    def test_zero_scores_are_included_and_not_treated_as_missing(self):
        Grade.objects.filter(enrollment=self.enrollment).update(score=0)

        report = get_student_class_average_report(self.student, self.course)

        self.assertEqual(report["student_average"], 0.0)
        self.assertIsNotNone(report["student_average"])
        self.assertEqual(report["assessment_rows"][0]["student_score"], 0)
        self.assertEqual(report["assessment_rows"][0]["class_average"], 53.33)
        self.assertEqual(report["course_comparison"], "below")

        self._login_student()
        response = self.client.get(
            reverse("my_grades_class_average"),
            {"course": self.course.pk}
        )
        self.assertContains(response, "0.0")
        self.assertContains(response, "Below average")
        self.assertContains(response, 'data-score-height="0.0"')

    def test_empty_datasets_are_handled(self):
        self.client.force_login(self.empty_student_user)
        empty_response = self.client.get(reverse("my_grades_class_average"))
        self.assertEqual(empty_response.status_code, 200)
        self.assertContains(
            empty_response,
            "You are not enrolled in any courses."
        )
        self.assertIsNone(empty_response.context["report"])

        self._login_student()
        response = self.client.get(
            reverse("my_grades_class_average"),
            {"course": self.empty_course.pk}
        )
        report = response.context["report"]
        self.assertEqual(response.status_code, 200)
        self.assertFalse(report["has_assessments"])
        self.assertIsNone(report["student_average"])
        self.assertTrue(report["student_average_unmeasured"])
        self.assertContains(
            response,
            "No assessments are configured for this course."
        )
        self.assertContains(response, "Unmeasured")

    def test_student_page_lists_configured_assessments_and_chart(self):
        self._login_student()
        response = self.client.get(
            reverse("my_grades_class_average"),
            {"course": self.course.pk}
        )

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "My Grades vs Class Average")
        self.assertContains(response, "Midterm")
        self.assertContains(response, "Project")
        self.assertContains(response, "Final")
        self.assertContains(response, "30.0%")
        self.assertContains(response, "40.0%")
        self.assertContains(response, "79.0")
        self.assertContains(response, "76.0")
        self.assertContains(response, "Above average")
        self.assertContains(response, "grouped-bar-chart")
        self.assertContains(response, 'data-score-height="80.0"')
        self.assertContains(response, reverse("my_grades_class_average"))

        dashboard = self.client.get(reverse("dashboard"))
        self.assertContains(dashboard, "My Grades vs Class Average")
        self.assertContains(dashboard, reverse("my_grades_class_average"))

    def test_student_can_select_any_enrolled_course(self):
        self._login_student()
        response = self.client.get(reverse("my_grades_class_average"))

        course_codes = [
            course.course_code for course in response.context["courses"]
        ]
        self.assertEqual(course_codes, ["CA101", "CA303"])
        self.assertNotIn("CA202", course_codes)

        selected = self.client.get(
            reverse("my_grades_class_average"),
            {"course": self.empty_course.pk}
        )
        self.assertEqual(
            selected.context["selected_course"],
            self.empty_course
        )

    def test_permissions_are_enforced_in_the_backend(self):
        url = reverse("my_grades_class_average")

        anonymous = self.client.get(url)
        self.assertEqual(anonymous.status_code, 302)
        self.assertIn("/login/", anonymous.url)

        self.client.force_login(self.viewer_user)
        viewer_response = self.client.get(url)
        self.assertEqual(viewer_response.status_code, 403)

        self.client.force_login(self.unlinked_student_user)
        unlinked = self.client.get(url)
        self.assertEqual(unlinked.status_code, 403)

        for user in (
            self.admin_user,
            self.instructor_user,
            self.department_head_user,
        ):
            with self.subTest(username=user.username):
                self.client.force_login(user)
                response = self.client.get(url)
                self.assertEqual(response.status_code, 200)
                self.assertTrue(response.context["can_select_student"])
                self.assertContains(response, "Student vs Class Average")
                self.assertContains(response, 'id="student"')

    def test_modified_urls_cannot_access_unenrolled_courses(self):
        self._login_student()

        missing_course = self.client.get(
            reverse("my_grades_class_average"),
            {"course": self.other_course.pk}
        )
        self.assertEqual(missing_course.status_code, 404)

        invalid_course = self.client.get(
            reverse("my_grades_class_average"),
            {"course": "abc"}
        )
        self.assertEqual(invalid_course.status_code, 404)

        tampered_student = self.client.get(
            reverse("my_grades_class_average"),
            {
                "course": self.course.pk,
                "student": self.other_student.pk,
            }
        )
        self.assertEqual(tampered_student.status_code, 403)

        own_student_param = self.client.get(
            reverse("my_grades_class_average"),
            {
                "course": self.course.pk,
                "student": self.student.pk,
            }
        )
        self.assertEqual(own_student_param.status_code, 200)
        self.assertEqual(
            own_student_param.context["report"]["student_average"],
            79.0
        )
        self.assertEqual(own_student_param.context["student"], self.student)
        self.assertFalse(own_student_param.context["can_select_student"])
        self.assertNotContains(own_student_param, 'id="student"')

    def test_class_averages_do_not_expose_other_students(self):
        self._login_student()
        response = self.client.get(
            reverse("my_grades_class_average"),
            {"course": self.course.pk}
        )
        content = response.content.decode()

        self.assertNotIn("CanSecret", content)
        self.assertNotIn("DemirSecret", content)
        self.assertNotIn("CA1002", content)
        self.assertNotIn("EceSecret", content)
        self.assertNotIn("KayaSecret", content)
        self.assertNotIn("CA1003", content)
        self.assertNotIn("91.25", content)
        self.assertNotContains(response, "CA202")

        report = response.context["report"]
        self.assertNotIn("students", report)
        self.assertNotIn("grades", report)
        for row in report["assessment_rows"]:
            self.assertNotIn("student", row)
            self.assertNotIn("enrollment", row)

    def test_query_count_does_not_grow_with_extra_classmates(self):
        self._login_student()
        url = reverse("my_grades_class_average") + f"?course={self.course.pk}"

        with CaptureQueriesContext(connection) as first:
            first_response = self.client.get(url)
        self.assertEqual(first_response.status_code, 200)
        baseline = len(first)

        extra_student = Student.objects.create(
            student_number="CA1099",
            first_name="Extra",
            last_name="Classmate",
            email="extra.ca@example.com"
        )
        extra_enrollment = Enrollment.objects.create(
            student=extra_student,
            course=self.course
        )
        Grade.objects.create(
            enrollment=extra_enrollment,
            assessment=self.midterm,
            score=55
        )

        with CaptureQueriesContext(connection) as second:
            second_response = self.client.get(url)
        self.assertEqual(second_response.status_code, 200)
        self.assertEqual(len(second), baseline)

    def test_incomplete_assessment_weights_are_labeled_provisional(self):
        self.final.weight = 20
        self.final.save(update_fields=["weight"])

        report = get_student_class_average_report(self.student, self.course)
        self.assertFalse(report["weights_complete"])
        self.assertTrue(report["student_average_provisional"])
        self.assertTrue(report["class_course_average_provisional"])

        self._login_student()
        response = self.client.get(
            reverse("my_grades_class_average"),
            {"course": self.course.pk}
        )
        self.assertContains(
            response,
            "Assessment weights do not total 100 percent"
        )
        self.assertContains(response, "Provisional")

    def test_staff_roles_can_open_the_feature_from_their_own_accounts(self):
        url = reverse("my_grades_class_average")

        for user in (
            self.admin_user,
            self.instructor_user,
            self.department_head_user,
        ):
            with self.subTest(username=user.username):
                self.client.force_login(user)
                dashboard = self.client.get(reverse("dashboard"))
                self.assertContains(dashboard, "Student vs Class Average")
                self.assertContains(dashboard, url)
                self.assertNotContains(dashboard, "My Grades vs Class Average")

                response = self.client.get(url)
                self.assertEqual(response.status_code, 200)
                self.assertTrue(response.context["can_select_student"])
                self.assertContains(response, "Select Course and Student")
                self.assertContains(response, "Student score")
                self.assertContains(response, "grouped-bar-chart")

        self.client.force_login(self.viewer_user)
        viewer_dashboard = self.client.get(reverse("dashboard"))
        self.assertNotContains(viewer_dashboard, url)
        self.assertNotContains(viewer_dashboard, "Student vs Class Average")
        self.assertNotContains(viewer_dashboard, "My Grades vs Class Average")

    def test_instructor_sees_only_assigned_courses(self):
        self.client.force_login(self.instructor_user)
        response = self.client.get(reverse("my_grades_class_average"))
        course_codes = [
            course.course_code for course in response.context["courses"]
        ]

        self.assertEqual(course_codes, ["CA101"])
        self.assertNotIn("CA202", course_codes)
        self.assertNotIn("CA303", course_codes)

        unassigned = self.client.get(
            reverse("my_grades_class_average"),
            {"course": self.other_course.pk}
        )
        self.assertEqual(unassigned.status_code, 404)

        empty_unassigned = self.client.get(
            reverse("my_grades_class_average"),
            {"course": self.empty_course.pk}
        )
        self.assertEqual(empty_unassigned.status_code, 404)

    def test_admin_and_department_head_can_select_any_course(self):
        for user in (self.admin_user, self.department_head_user):
            with self.subTest(username=user.username):
                self.client.force_login(user)
                response = self.client.get(reverse("my_grades_class_average"))
                course_codes = [
                    course.course_code for course in response.context["courses"]
                ]
                self.assertEqual(course_codes, ["CA101", "CA202", "CA303"])

                selected = self.client.get(
                    reverse("my_grades_class_average"),
                    {
                        "course": self.other_course.pk,
                        "student": self.other_student.pk,
                    }
                )
                self.assertEqual(selected.status_code, 200)
                self.assertEqual(
                    selected.context["selected_course"],
                    self.other_course
                )
                self.assertEqual(
                    selected.context["student"],
                    self.other_student
                )
                self.assertEqual(
                    selected.context["report"]["student_average"],
                    91.25
                )
                self.assertContains(selected, "CanSecret")
                self.assertContains(selected, "CA1002")

    def test_staff_can_select_an_enrolled_student(self):
        self.client.force_login(self.instructor_user)
        response = self.client.get(
            reverse("my_grades_class_average"),
            {
                "course": self.course.pk,
                "student": self.other_student.pk,
            }
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context["student"], self.other_student)
        self.assertEqual(response.context["report"]["student_average"], 49.0)
        self.assertContains(response, "CanSecret")
        self.assertContains(response, "49.0")
        self.assertContains(response, "Below average")

        student_ids = [
            enrolled.id for enrolled in response.context["students"]
        ]
        self.assertEqual(
            set(student_ids),
            {self.student.id, self.other_student.id, self.third_student.id}
        )

    def test_staff_cannot_select_a_student_outside_the_course(self):
        outsider = Student.objects.create(
            student_number="CA1888",
            first_name="Outside",
            last_name="Student",
            email="outside.ca@example.com"
        )
        Enrollment.objects.create(
            student=outsider,
            course=self.other_course
        )

        for user in (
            self.admin_user,
            self.instructor_user,
            self.department_head_user,
        ):
            with self.subTest(username=user.username):
                self.client.force_login(user)
                response = self.client.get(
                    reverse("my_grades_class_average"),
                    {
                        "course": self.course.pk,
                        "student": outsider.pk,
                    }
                )
                self.assertEqual(response.status_code, 404)

        self.client.force_login(self.instructor_user)
        invalid_student = self.client.get(
            reverse("my_grades_class_average"),
            {
                "course": self.course.pk,
                "student": "abc",
            }
        )
        self.assertEqual(invalid_student.status_code, 404)
