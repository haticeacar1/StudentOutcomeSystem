from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.db import connection
from django.test import TestCase
from django.test.utils import CaptureQueriesContext
from django.urls import reverse

from .models import Assessment, Course, Enrollment, Grade, Student
from .services import (
    calculate_weighted_course_average,
    get_grouped_course_grade_cards,
    sort_course_assessments,
)


User = get_user_model()


class GroupedCourseGradeTests(TestCase):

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
            username="gg_admin",
            password="testpass123"
        )
        cls.instructor_user = User.objects.create_user(
            username="gg_instructor",
            password="testpass123"
        )
        cls.department_head_user = User.objects.create_user(
            username="gg_department_head",
            password="testpass123"
        )
        cls.viewer_user = User.objects.create_user(
            username="gg_viewer",
            password="testpass123"
        )
        cls.student_user = User.objects.create_user(
            username="gg_student",
            password="testpass123"
        )
        cls.other_student_user = User.objects.create_user(
            username="gg_other_student",
            password="testpass123"
        )

        cls.admin_user.groups.add(cls.groups["Admin"])
        cls.instructor_user.groups.add(cls.groups["Instructor"])
        cls.department_head_user.groups.add(cls.groups["Department Head"])
        cls.viewer_user.groups.add(cls.groups["Viewer"])
        cls.student_user.groups.add(cls.groups["Student"])
        cls.other_student_user.groups.add(cls.groups["Student"])

        cls.course_b = Course.objects.create(
            course_code="GG202",
            course_name="Grouped Course B",
            semester="Spring 2026"
        )
        cls.course_a = Course.objects.create(
            course_code="GG101",
            course_name="Grouped Course A",
            semester="Fall 2026"
        )
        cls.course_a.instructors.add(cls.instructor_user)

        cls.student = Student.objects.create(
            user=cls.student_user,
            student_number="GG1001",
            first_name="Ada",
            last_name="Yilmaz",
            email="ada.gg@example.com"
        )
        cls.other_student = Student.objects.create(
            user=cls.other_student_user,
            student_number="GG1002",
            first_name="Can",
            last_name="Demir",
            email="can.gg@example.com"
        )

        cls.enrollment_a = Enrollment.objects.create(
            student=cls.student,
            course=cls.course_a
        )
        cls.other_enrollment_a = Enrollment.objects.create(
            student=cls.other_student,
            course=cls.course_a
        )
        cls.enrollment_b = Enrollment.objects.create(
            student=cls.student,
            course=cls.course_b
        )

        cls.final_a = Assessment.objects.create(
            course=cls.course_a,
            name="Final",
            weight=40
        )
        cls.quiz_a = Assessment.objects.create(
            course=cls.course_a,
            name="Quiz",
            weight=0
        )
        cls.midterm_a = Assessment.objects.create(
            course=cls.course_a,
            name="Midterm",
            weight=30
        )
        cls.project_a = Assessment.objects.create(
            course=cls.course_a,
            name="Project",
            weight=30
        )
        cls.midterm_b = Assessment.objects.create(
            course=cls.course_b,
            name="Midterm",
            weight=100
        )

        Grade.objects.create(
            enrollment=cls.enrollment_a,
            assessment=cls.midterm_a,
            score=80
        )
        Grade.objects.create(
            enrollment=cls.enrollment_a,
            assessment=cls.project_a,
            score=90
        )
        Grade.objects.create(
            enrollment=cls.enrollment_a,
            assessment=cls.final_a,
            score=0
        )
        Grade.objects.create(
            enrollment=cls.other_enrollment_a,
            assessment=cls.midterm_a,
            score=70
        )
        Grade.objects.create(
            enrollment=cls.other_enrollment_a,
            assessment=cls.project_a,
            score=60
        )
        Grade.objects.create(
            enrollment=cls.enrollment_b,
            assessment=cls.midterm_b,
            score=88
        )

        cls.student_grade_a = Grade.objects.get(
            enrollment=cls.enrollment_a,
            assessment=cls.midterm_a
        )

    def _login(self, user):
        self.client.force_login(user)

    def test_assessments_are_ordered_midterm_project_final_then_others(self):
        ordered = sort_course_assessments([
            self.final_a,
            self.quiz_a,
            self.project_a,
            self.midterm_a,
        ])
        self.assertEqual(
            [assessment.name for assessment in ordered],
            ["Midterm", "Project", "Final", "Quiz"]
        )

    def test_student_sees_one_card_per_enrolled_course(self):
        self._login(self.student_user)
        response = self.client.get(reverse("grade_list"))

        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.context["student_view"])
        course_codes = [
            card["course"].course_code
            for card in response.context["course_cards"]
        ]
        self.assertEqual(course_codes, ["GG101", "GG202"])
        self.assertContains(response, "Grouped Course A")
        self.assertContains(response, "Fall 2026")
        self.assertContains(response, "GG101")
        self.assertNotContains(response, 'id="student"')
        self.assertNotContains(response, "Can")
        self.assertNotContains(response, "GG1002")
        self.assertNotContains(response, "Class average")

    def test_student_card_lists_assessments_in_standard_order(self):
        self._login(self.student_user)
        response = self.client.get(
            reverse("grade_list"),
            {"course": self.course_a.pk}
        )
        card = response.context["course_cards"][0]
        names = [
            row["assessment"].name for row in card["assessment_rows"]
        ]
        self.assertEqual(names, ["Midterm", "Project", "Final", "Quiz"])
        self.assertContains(response, "Midterm")
        self.assertContains(response, "Project")
        self.assertContains(response, "Final")
        self.assertContains(response, "Quiz")

    def test_missing_grades_are_shown_as_na_and_zero_is_kept(self):
        self._login(self.student_user)
        response = self.client.get(
            reverse("grade_list"),
            {"course": self.course_a.pk}
        )
        card = response.context["course_cards"][0]
        scores = {
            row["assessment"].name: row["score"]
            for row in card["assessment_rows"]
        }

        self.assertEqual(scores["Midterm"], 80)
        self.assertEqual(scores["Final"], 0)
        self.assertIsNone(scores["Quiz"])
        self.assertContains(response, "N/A")
        self.assertContains(response, "0.0")

    def test_student_weighted_average_reuses_existing_calculation(self):
        cards = get_grouped_course_grade_cards(
            [self.course_a],
            student=self.student,
            student_view=True
        )
        expected, _weight, _count = calculate_weighted_course_average(
            sort_course_assessments([
                self.midterm_a,
                self.project_a,
                self.final_a,
                self.quiz_a,
            ]),
            {
                self.midterm_a.id: 80,
                self.project_a.id: 90,
                self.final_a.id: 0,
            }
        )

        self.assertEqual(cards[0]["weighted_average"], expected)
        self.assertEqual(expected, 51.0)

        self._login(self.student_user)
        response = self.client.get(
            reverse("grade_list"),
            {"course": self.course_a.pk}
        )
        self.assertContains(response, "Weighted course average")
        self.assertContains(response, "51.0")

    def test_staff_course_card_shows_student_rows_and_class_average(self):
        self._login(self.instructor_user)
        response = self.client.get(reverse("grade_list"))
        card = response.context["course_cards"][0]

        self.assertEqual(card["course"], self.course_a)
        self.assertEqual(
            [assessment.name for assessment in card["assessments"]],
            ["Midterm", "Project", "Final", "Quiz"]
        )
        self.assertEqual(len(card["student_rows"]), 2)
        self.assertContains(response, "Ada")
        self.assertContains(response, "Can")
        self.assertContains(response, "Class average")
        self.assertContains(response, 'id="student"')
        self.assertContains(response, "course-grade-card")

        class_midterm = card["class_assessment_averages"][0]["average"]
        self.assertEqual(class_midterm, 75.0)
        self.assertEqual(card["student_rows"][1]["weighted_average"], 51.0)

    def test_courses_are_sorted_by_course_code(self):
        self._login(self.admin_user)
        response = self.client.get(reverse("grade_list"))
        course_codes = [
            card["course"].course_code
            for card in response.context["course_cards"]
        ]
        self.assertEqual(course_codes, ["GG101", "GG202"])

    def test_instructor_sees_only_assigned_courses(self):
        self._login(self.instructor_user)
        response = self.client.get(reverse("grade_list"))
        course_codes = [
            card["course"].course_code
            for card in response.context["course_cards"]
        ]
        self.assertEqual(course_codes, ["GG101"])
        self.assertNotContains(response, "GG202")

        unassigned = self.client.get(
            reverse("grade_list"),
            {"course": self.course_b.pk}
        )
        self.assertEqual(unassigned.status_code, 404)

    def test_department_head_admin_and_viewer_see_all_courses(self):
        for user in (
            self.admin_user,
            self.department_head_user,
            self.viewer_user,
        ):
            with self.subTest(username=user.username):
                self._login(user)
                response = self.client.get(reverse("grade_list"))
                course_codes = [
                    card["course"].course_code
                    for card in response.context["course_cards"]
                ]
                self.assertEqual(course_codes, ["GG101", "GG202"])

    def test_staff_can_filter_by_course_and_student(self):
        self._login(self.admin_user)
        response = self.client.get(
            reverse("grade_list"),
            {
                "course": self.course_a.pk,
                "student": self.other_student.pk,
            }
        )
        cards = response.context["course_cards"]
        self.assertEqual(len(cards), 1)
        self.assertEqual(cards[0]["course"], self.course_a)
        self.assertEqual(len(cards[0]["student_rows"]), 1)
        self.assertEqual(
            cards[0]["student_rows"][0]["student"],
            self.other_student
        )
        self.assertContains(response, "Can Demir")
        self.assertNotContains(response, "<strong>Ada Yilmaz</strong>")
        self.assertContains(response, "Class average")

    def test_staff_cannot_filter_to_a_student_outside_the_course(self):
        outsider = Student.objects.create(
            student_number="GG1888",
            first_name="Outside",
            last_name="Student",
            email="outside.gg@example.com"
        )
        Enrollment.objects.create(
            student=outsider,
            course=self.course_b
        )

        self._login(self.instructor_user)
        response = self.client.get(
            reverse("grade_list"),
            {
                "course": self.course_a.pk,
                "student": outsider.pk,
            }
        )
        self.assertEqual(response.status_code, 404)

    def test_student_cannot_request_another_students_grades(self):
        self._login(self.student_user)
        response = self.client.get(
            reverse("grade_list"),
            {"student": self.other_student.pk}
        )
        self.assertEqual(response.status_code, 403)

        unenrolled = self.client.get(
            reverse("grade_list"),
            {"course": 99999}
        )
        self.assertEqual(unenrolled.status_code, 404)

    def test_role_permissions_for_grade_actions_are_preserved(self):
        self._login(self.instructor_user)
        instructor_page = self.client.get(reverse("grade_list"))
        self.assertContains(instructor_page, "Bulk Grade Import")
        self.assertContains(instructor_page, "Add Grade")
        self.assertContains(
            instructor_page,
            reverse("grade_edit", args=[self.student_grade_a.pk])
        )
        self.assertContains(
            instructor_page,
            reverse("grade_delete", args=[self.student_grade_a.pk])
        )

        for user in (
            self.student_user,
            self.department_head_user,
            self.viewer_user,
        ):
            with self.subTest(username=user.username):
                self._login(user)
                response = self.client.get(reverse("grade_list"))
                self.assertEqual(response.status_code, 200)
                self.assertNotContains(response, "Bulk Grade Import")
                self.assertNotContains(response, "Add Grade")
                self.assertNotContains(
                    response,
                    reverse("grade_edit", args=[self.student_grade_a.pk])
                )
                self.assertNotContains(
                    response,
                    reverse("grade_delete", args=[self.student_grade_a.pk])
                )

    def test_query_count_does_not_grow_with_extra_students(self):
        self._login(self.admin_user)
        url = reverse("grade_list")

        with CaptureQueriesContext(connection) as first:
            first_response = self.client.get(url)
        self.assertEqual(first_response.status_code, 200)
        baseline = len(first)

        extra_student = Student.objects.create(
            student_number="GG1099",
            first_name="Extra",
            last_name="Student",
            email="extra.gg@example.com"
        )
        extra_enrollment = Enrollment.objects.create(
            student=extra_student,
            course=self.course_a
        )
        Grade.objects.create(
            enrollment=extra_enrollment,
            assessment=self.midterm_a,
            score=77
        )

        with CaptureQueriesContext(connection) as second:
            second_response = self.client.get(url)
        self.assertEqual(second_response.status_code, 200)
        self.assertEqual(len(second), baseline)
