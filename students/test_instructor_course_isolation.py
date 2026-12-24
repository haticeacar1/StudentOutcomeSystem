from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.core.files.uploadedfile import SimpleUploadedFile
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


User = get_user_model()


class InstructorCourseIsolationTests(TestCase):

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

        cls.instructor1 = User.objects.create_user(
            username="iso_instructor1",
            password="testpass123",
        )
        cls.instructor2 = User.objects.create_user(
            username="iso_instructor2",
            password="testpass123",
        )
        cls.department_head = User.objects.create_user(
            username="iso_head",
            password="testpass123",
        )
        cls.admin = User.objects.create_user(
            username="iso_admin",
            password="testpass123",
        )
        cls.student_user = User.objects.create_user(
            username="iso_student",
            password="testpass123",
        )
        cls.instructor1.groups.add(cls.groups["Instructor"])
        cls.instructor2.groups.add(cls.groups["Instructor"])
        cls.department_head.groups.add(cls.groups["Department Head"])
        cls.admin.groups.add(cls.groups["Admin"])
        cls.student_user.groups.add(cls.groups["Student"])

        cls.student = Student.objects.create(
            user=cls.student_user,
            student_number="ISO1001",
            first_name="Iso",
            last_name="Student",
            email="iso.student@example.com",
        )
        cls.other_student = Student.objects.create(
            student_number="ISO1002",
            first_name="Other",
            last_name="Student",
            email="iso.other@example.com",
        )

        cls.course_a = Course.objects.create(
            course_code="ISO301",
            course_name="Instructor One Course",
            semester="Fall 2026",
        )
        cls.course_b = Course.objects.create(
            course_code="ISO102",
            course_name="Instructor Two Course",
            semester="Fall 2026",
        )
        cls.course_a.instructors.add(cls.instructor1)
        cls.course_b.instructors.add(cls.instructor2)

        cls.enrollment_a = Enrollment.objects.create(
            student=cls.student,
            course=cls.course_a,
        )
        cls.enrollment_b = Enrollment.objects.create(
            student=cls.student,
            course=cls.course_b,
        )
        cls.other_enrollment_b = Enrollment.objects.create(
            student=cls.other_student,
            course=cls.course_b,
        )

        cls.assessment_a = Assessment.objects.create(
            course=cls.course_a,
            name="Midterm",
            weight=30,
        )
        cls.assessment_b = Assessment.objects.create(
            course=cls.course_b,
            name="Midterm",
            weight=30,
        )
        cls.grade_a = Grade.objects.create(
            enrollment=cls.enrollment_a,
            assessment=cls.assessment_a,
            score=81,
        )
        cls.grade_b = Grade.objects.create(
            enrollment=cls.enrollment_b,
            assessment=cls.assessment_b,
            score=74,
        )

        cls.lo_a = LearningOutcome.objects.create(
            course=cls.course_a,
            code="LO1",
            description="Instructor one outcome",
        )
        cls.lo_b = LearningOutcome.objects.create(
            course=cls.course_b,
            code="LO1",
            description="Instructor two outcome",
        )
        cls.po = ProgramOutcome.objects.create(
            code=1,
            description="Isolation program outcome",
        )
        cls.mapping_a = AssessmentLearningOutcome.objects.create(
            assessment=cls.assessment_a,
            learning_outcome=cls.lo_a,
            weight=1.0,
        )
        cls.mapping_b = AssessmentLearningOutcome.objects.create(
            assessment=cls.assessment_b,
            learning_outcome=cls.lo_b,
            weight=1.0,
        )
        cls.lo_po_a = LearningOutcomeProgramOutcome.objects.create(
            learning_outcome=cls.lo_a,
            program_outcome=cls.po,
            weight=4,
        )
        cls.lo_po_b = LearningOutcomeProgramOutcome.objects.create(
            learning_outcome=cls.lo_b,
            program_outcome=cls.po,
            weight=3,
        )

    def _login(self, user):
        self.client.force_login(user)

    def test_instructors_see_only_assigned_courses_across_lists(self):
        cases = (
            (self.instructor1, self.course_a, self.course_b),
            (self.instructor2, self.course_b, self.course_a),
        )

        for instructor, visible, hidden in cases:
            with self.subTest(username=instructor.username):
                self._login(instructor)

                dashboard = self.client.get(reverse("dashboard"))
                self.assertEqual(dashboard.context["course_count"], 1)

                courses = self.client.get(reverse("course_list"))
                self.assertEqual(list(courses.context["courses"]), [visible])
                self.assertNotContains(courses, hidden.course_code)

                enrollments = self.client.get(reverse("enrollment_list"))
                enrollment_courses = {
                    enrollment.course_id
                    for enrollment in enrollments.context["enrollments"]
                }
                self.assertEqual(enrollment_courses, {visible.id})

                assessments = self.client.get(reverse("assessment_list"))
                self.assertEqual(
                    {assessment.course_id for assessment in assessments.context["assessments"]},
                    {visible.id},
                )

                grades = self.client.get(reverse("grade_list"))
                self.assertContains(grades, visible.course_code)
                self.assertNotContains(grades, hidden.course_code)

                outcomes = self.client.get(reverse("learning_outcome_list"))
                self.assertEqual(
                    {outcome.course_id for outcome in outcomes.context["outcomes"]},
                    {visible.id},
                )

                mappings = self.client.get(reverse("assessment_lo_list"))
                self.assertEqual(
                    {
                        mapping.assessment.course_id
                        for mapping in mappings.context["mappings"]
                    },
                    {visible.id},
                )

                lo_po = self.client.get(reverse("lo_po_list"))
                self.assertEqual(
                    {
                        mapping.learning_outcome.course_id
                        for mapping in lo_po.context["mappings"]
                    },
                    {visible.id},
                )

    def test_instructor_student_list_is_limited_to_assigned_courses(self):
        self._login(self.instructor1)
        response = self.client.get(reverse("student_list"))
        self.assertEqual(list(response.context["students"]), [self.student])

        self._login(self.instructor2)
        response = self.client.get(reverse("student_list"))
        self.assertEqual(
            set(response.context["students"]),
            {self.student, self.other_student},
        )

    def test_department_head_and_admin_see_both_instructors_courses(self):
        for user in (self.department_head, self.admin):
            with self.subTest(username=user.username):
                self._login(user)
                response = self.client.get(reverse("course_list"))
                self.assertEqual(
                    set(response.context["courses"]),
                    {self.course_a, self.course_b},
                )

    def test_student_sees_both_enrolled_courses(self):
        self._login(self.student_user)
        response = self.client.get(reverse("course_list"))
        self.assertEqual(
            set(response.context["courses"]),
            {self.course_a, self.course_b},
        )

        grades = self.client.get(reverse("grade_list"))
        self.assertContains(grades, self.course_a.course_code)
        self.assertContains(grades, self.course_b.course_code)

    def test_instructor_cannot_open_or_modify_other_course_records(self):
        self._login(self.instructor1)

        self.assertEqual(
            self.client.get(reverse("grade_edit", args=[self.grade_b.pk])).status_code,
            403,
        )
        self.assertEqual(
            self.client.post(
                reverse("grade_edit", args=[self.grade_b.pk]),
                {
                    "enrollment": self.enrollment_b.pk,
                    "assessment": self.assessment_b.pk,
                    "score": 10,
                },
            ).status_code,
            403,
        )
        self.grade_b.refresh_from_db()
        self.assertEqual(self.grade_b.score, 74)

        self.assertEqual(
            self.client.get(
                reverse("learning_outcome_edit", args=[self.lo_b.pk])
            ).status_code,
            403,
        )
        self.assertEqual(
            self.client.get(
                reverse("assessment_lo_edit", args=[self.mapping_b.pk])
            ).status_code,
            404,
        )

        grade_filter = self.client.get(
            reverse("grade_list") + f"?course={self.course_b.pk}"
        )
        self.assertEqual(grade_filter.status_code, 404)

        report = self.client.get(
            reverse("course_po_report") + f"?course={self.course_b.pk}"
        )
        self.assertEqual(report.status_code, 404)

        comparison = self.client.get(
            reverse("my_grades_class_average") + f"?course={self.course_b.pk}"
        )
        self.assertEqual(comparison.status_code, 404)

    def test_instructor_csv_import_rejects_other_course_assessment(self):
        self._login(self.instructor1)
        csv_file = SimpleUploadedFile(
            "grades.csv",
            b"student_number,score\nISO1001,55\n",
            content_type="text/csv",
        )

        response = self.client.post(
            reverse("grade_csv_upload"),
            {
                "assessment": self.assessment_b.pk,
                "csv_file": csv_file,
            },
        )

        self.assertEqual(response.status_code, 403)
        self.grade_b.refresh_from_db()
        self.assertEqual(self.grade_b.score, 74)
        self.assertFalse(
            Grade.objects.filter(
                enrollment=self.enrollment_b,
                assessment=self.assessment_b,
                score=55,
            ).exists()
        )
