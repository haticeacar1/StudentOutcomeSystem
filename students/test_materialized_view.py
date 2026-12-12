from unittest import skipUnless

from django.db import connection
from django.test import TestCase

from .models import (
    Student,
    Course,
    Enrollment,
    Grade,
    Assessment,
    LearningOutcome,
    ProgramOutcome,
    AssessmentLearningOutcome,
    LearningOutcomeProgramOutcome,
)
from .services import calculate_po_score


@skipUnless(
    connection.vendor == "postgresql",
    "PostgreSQL required",
)
class MaterializedViewTest(TestCase):

    def test_course_po_report(self):
        course = Course.objects.create(
            course_code="MV101",
            course_name="Test Course",
            semester="Fall",
        )

        po = ProgramOutcome.objects.create(
            code=101,
            description="Test PO",
        )

        lo1 = LearningOutcome.objects.create(
            course=course,
            code="LO1",
            description="First LO",
        )

        lo2 = LearningOutcome.objects.create(
            course=course,
            code="LO2",
            description="Second LO",
        )

        LearningOutcomeProgramOutcome.objects.create(
            learning_outcome=lo1,
            program_outcome=po,
            weight=3,
        )

        LearningOutcomeProgramOutcome.objects.create(
            learning_outcome=lo2,
            program_outcome=po,
            weight=2,
        )

        midterm = Assessment.objects.create(
            course=course,
            name="Midterm",
            weight=60,
        )

        final = Assessment.objects.create(
            course=course,
            name="Final",
            weight=40,
        )

        AssessmentLearningOutcome.objects.create(
            assessment=midterm,
            learning_outcome=lo1,
            weight=1,
        )

        AssessmentLearningOutcome.objects.create(
            assessment=final,
            learning_outcome=lo2,
            weight=1,
        )

        enrollments = []

        for i in range(3):
            student = Student.objects.create(
                student_number=f"MV{i}",
                first_name="Test",
                last_name=f"Student{i}",
                email=f"mv{i}@example.com",
            )

            enrollment = Enrollment.objects.create(
                student=student,
                course=course,
            )

            enrollments.append(enrollment)

        Grade.objects.create(
            enrollment=enrollments[0],
            assessment=midterm,
            score=90,
        )

        Grade.objects.create(
            enrollment=enrollments[0],
            assessment=final,
            score=80,
        )

        Grade.objects.create(
            enrollment=enrollments[1],
            assessment=midterm,
            score=70,
        )

        scores = [
            calculate_po_score(e.id, po.id)
            for e in enrollments
        ]

        self.assertEqual(scores, [86.0, 70.0, None])

        valid_scores = [
            score for score in scores
            if score is not None
        ]

        expected_average = round(
            sum(valid_scores) / len(valid_scores), 2
        )

        with connection.cursor() as cursor:
            cursor.execute(
                "REFRESH MATERIALIZED VIEW course_po_report_mv"
            )

            cursor.execute("""
                SELECT student_count, average_score
                FROM course_po_report_mv
                WHERE course_id = %s
                AND program_outcome_id = %s
            """, [course.id, po.id])

            count, average = cursor.fetchone()

        self.assertEqual(count, 2)
        self.assertEqual(float(average), expected_average)
        self.assertEqual(float(average), 78.0)