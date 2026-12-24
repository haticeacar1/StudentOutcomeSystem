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
    Student,
)


User = get_user_model()


class CourseReassignmentIntegrityTests(TestCase):

    def setUp(self):
        admin_group, _ = Group.objects.get_or_create(name="Admin")
        self.admin = User.objects.create_user(
            username="reassign_admin",
            password="testpass123"
        )
        self.admin.groups.add(admin_group)
        self.client.force_login(self.admin)

        self.course_a = Course.objects.create(
            course_code="REA101",
            course_name="Course A",
            semester="Fall"
        )
        self.course_b = Course.objects.create(
            course_code="REA102",
            course_name="Course B",
            semester="Spring"
        )
        self.student = Student.objects.create(
            student_number="REA1",
            first_name="Ada",
            last_name="Reassign",
            email="rea@example.com"
        )
        self.enrollment = Enrollment.objects.create(
            student=self.student,
            course=self.course_a
        )
        self.assessment = Assessment.objects.create(
            course=self.course_a,
            name="Midterm",
            weight=40
        )
        self.learning_outcome = LearningOutcome.objects.create(
            course=self.course_a,
            code="LO1",
            description="Original outcome"
        )

    def test_assessment_with_grades_cannot_move_to_another_course(self):
        Grade.objects.create(
            enrollment=self.enrollment,
            assessment=self.assessment,
            score=80
        )

        response = self.client.post(
            reverse("assessment_edit", args=[self.assessment.pk]),
            {
                "course": self.course_b.pk,
                "name": "Midterm",
                "weight": 40,
            }
        )

        self.assessment.refresh_from_db()
        self.assertEqual(response.status_code, 200)
        self.assertEqual(self.assessment.course, self.course_a)
        self.assertContains(
            response,
            "This assessment cannot be moved to another course while grades exist."
        )

    def test_assessment_with_mappings_cannot_move_to_another_course(self):
        AssessmentLearningOutcome.objects.create(
            assessment=self.assessment,
            learning_outcome=self.learning_outcome,
            weight=1
        )

        response = self.client.post(
            reverse("assessment_edit", args=[self.assessment.pk]),
            {
                "course": self.course_b.pk,
                "name": "Midterm",
                "weight": 40,
            }
        )

        self.assessment.refresh_from_db()
        self.assertEqual(response.status_code, 200)
        self.assertEqual(self.assessment.course, self.course_a)
        self.assertContains(
            response,
            "This assessment cannot be moved to another course while learning outcome mappings exist."
        )

    def test_unlinked_assessment_can_move_to_another_course(self):
        response = self.client.post(
            reverse("assessment_edit", args=[self.assessment.pk]),
            {
                "course": self.course_b.pk,
                "name": "Midterm",
                "weight": 40,
            }
        )

        self.assessment.refresh_from_db()
        self.assertRedirects(response, reverse("assessment_list"))
        self.assertEqual(self.assessment.course, self.course_b)

    def test_learning_outcome_with_mappings_cannot_move_to_another_course(self):
        AssessmentLearningOutcome.objects.create(
            assessment=self.assessment,
            learning_outcome=self.learning_outcome,
            weight=1
        )

        response = self.client.post(
            reverse("learning_outcome_edit", args=[self.learning_outcome.pk]),
            {
                "course": self.course_b.pk,
                "code": "LO1",
                "description": "Original outcome",
            }
        )

        self.learning_outcome.refresh_from_db()
        self.assertEqual(response.status_code, 200)
        self.assertEqual(self.learning_outcome.course, self.course_a)
        self.assertContains(
            response,
            "This learning outcome cannot be moved to another course while assessment mappings exist."
        )

    def test_learning_outcome_cannot_move_onto_duplicate_code(self):
        LearningOutcome.objects.create(
            course=self.course_b,
            code="LO1",
            description="Existing outcome"
        )

        response = self.client.post(
            reverse("learning_outcome_edit", args=[self.learning_outcome.pk]),
            {
                "course": self.course_b.pk,
                "code": "LO1",
                "description": "Original outcome",
            }
        )

        self.learning_outcome.refresh_from_db()
        self.assertEqual(response.status_code, 200)
        self.assertEqual(self.learning_outcome.course, self.course_a)
        self.assertContains(
            response,
            "This course already has a learning outcome with that code."
        )

    def test_enrollment_with_grades_cannot_be_reassigned(self):
        Grade.objects.create(
            enrollment=self.enrollment,
            assessment=self.assessment,
            score=75
        )

        response = self.client.post(
            reverse("enrollment_edit", args=[self.enrollment.pk]),
            {
                "student": self.student.pk,
                "course": self.course_b.pk,
            }
        )

        self.enrollment.refresh_from_db()
        self.assertEqual(response.status_code, 200)
        self.assertEqual(self.enrollment.course, self.course_a)
        self.assertContains(
            response,
            "This enrollment cannot be reassigned while grades exist."
        )
