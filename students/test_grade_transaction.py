from django.contrib.auth.models import User
from django.test import TestCase
from django.urls import reverse
from django.contrib.auth.models import User, Group
from .models import Student, Course, Enrollment, Assessment, Grade


class GradeEditTransactionTests(TestCase):

    def setUp(self):
        user = User.objects.create_user(
            username="teacher",
            password="test-pass-123"
        )

        instructor_group, created = Group.objects.get_or_create(
            name="Instructor"
        )
        user.groups.add(instructor_group)

        self.client.force_login(user)

        student = Student.objects.create(
            student_number="1001",
            first_name="Elif",
            last_name="Yilmaz",
            email="elif@example.com"
        )
        course = Course.objects.create(
            course_code="CSE311",
            course_name="Software Engineering",
            semester="Fall"
        )
        course.instructors.add(user)

        self.enrollment = Enrollment.objects.create(
            student=student,
            course=course
        )
        self.assessment = Assessment.objects.create(
            course=course,
            name="Midterm",
            weight=60
        )
        self.grade = Grade.objects.create(
            enrollment=self.enrollment,
            assessment=self.assessment,
            score=90
        )
        self.url = reverse("grade_edit", args=[self.grade.pk])

    def test_valid_edit_saves_new_score(self):
        response = self.client.post(self.url, {
            "enrollment": self.enrollment.pk,
            "assessment": self.assessment.pk,
            "score": 70,
        })

        self.assertRedirects(response, reverse("grade_list"))
        self.grade.refresh_from_db()
        self.assertEqual(self.grade.score, 70)

    def test_invalid_edit_keeps_old_score(self):
        response = self.client.post(self.url, {
            "enrollment": self.enrollment.pk,
            "assessment": self.assessment.pk,
            "score": 150,
        })

        self.assertEqual(response.status_code, 200)
        self.grade.refresh_from_db()
        self.assertEqual(self.grade.score, 90)

    def test_non_finite_score_is_rejected(self):
        response = self.client.post(self.url, {
            "enrollment": self.enrollment.pk,
            "assessment": self.assessment.pk,
            "score": "nan",
        })

        self.assertEqual(response.status_code, 200)
        self.grade.refresh_from_db()
        self.assertEqual(self.grade.score, 90)