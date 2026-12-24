from unittest import skipUnless

from django.core.files.uploadedfile import SimpleUploadedFile
from django.db import connection
from django.test import TestCase, TransactionTestCase
from django.test.utils import CaptureQueriesContext

from .csv_import import import_grades_from_csv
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


def _refresh_query_count(captured_queries):
    return sum(
        1
        for query in captured_queries
        if "REFRESH MATERIALIZED VIEW" in query["sql"].upper()
    )


@skipUnless(
    connection.vendor == "postgresql",
    "PostgreSQL required",
)
class BulkGradeImportMaterializedViewTests(TransactionTestCase):

    def setUp(self):
        self.course = Course.objects.create(
            course_code="MVCSV",
            course_name="CSV Course",
            semester="Fall",
        )
        self.assessment = Assessment.objects.create(
            course=self.course,
            name="Midterm",
            weight=100,
        )
        self.enrollments = []
        for index in range(50):
            student = Student.objects.create(
                student_number=f"MVC{index}",
                first_name="Csv",
                last_name=f"Student{index}",
                email=f"mvcsv{index}@example.com",
            )
            self.enrollments.append(
                Enrollment.objects.create(student=student, course=self.course)
            )

    def test_bulk_csv_import_refreshes_materialized_view_once(self):
        rows = ["student_number,score"]
        rows.extend(f"MVC{index},{70 + (index % 20)}" for index in range(50))
        csv_file = SimpleUploadedFile(
            "grades.csv",
            ("\n".join(rows) + "\n").encode(),
            content_type="text/csv",
        )

        with CaptureQueriesContext(connection) as captured:
            saved_count, errors = import_grades_from_csv(
                csv_file,
                self.assessment
            )

        self.assertEqual(saved_count, 50)
        self.assertEqual(errors, [])
        self.assertEqual(Grade.objects.count(), 50)
        self.assertEqual(_refresh_query_count(captured.captured_queries), 1)

    def test_failed_csv_import_does_not_refresh_or_change_grades(self):
        Grade.objects.create(
            enrollment=self.enrollments[0],
            assessment=self.assessment,
            score=55,
        )
        csv_file = SimpleUploadedFile(
            "grades.csv",
            b"student_number,score\nMVC0,90\nMVC1,nan\n",
            content_type="text/csv",
        )

        with CaptureQueriesContext(connection) as captured:
            saved_count, errors = import_grades_from_csv(
                csv_file,
                self.assessment
            )

        self.assertEqual(saved_count, 0)
        self.assertTrue(errors)
        self.assertEqual(Grade.objects.count(), 1)
        self.assertEqual(Grade.objects.get().score, 55)
        self.assertEqual(_refresh_query_count(captured.captured_queries), 0)
