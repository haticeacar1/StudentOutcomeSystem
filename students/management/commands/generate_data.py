
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from students.models import (
    Student,
    Course,
    ProgramOutcome,
    LearningOutcome,
    LearningOutcomeProgramOutcome,
    Enrollment,
    Assessment,
    Grade,
    AssessmentLearningOutcome,
)


class Command(BaseCommand):
    help = "Generate realistic test data for the Student Outcome System"

    def add_arguments(self, parser):
        parser.add_argument("--students", type=int, default=100)
        parser.add_argument("--courses", type=int, default=10)
        parser.add_argument("--program-outcomes", type=int, default=5)
        parser.add_argument("--learning-outcomes-per-course", type=int, default=3)
        parser.add_argument("--enrollments-per-student", type=int, default=3)

    @transaction.atomic
    def handle(self, *args, **options):
        student_count = options["students"]
        course_count = options["courses"]
        po_count = options["program_outcomes"]
        lo_count = options["learning_outcomes_per_course"]
        enrollment_count = options["enrollments_per_student"]

        if min(student_count, course_count, po_count, lo_count) < 1:
            raise CommandError("All data counts must be at least 1.")

        if enrollment_count < 1 or enrollment_count > course_count:
            raise CommandError(
                "Enrollments per student must be between 1 and the course count."
            )

        if 9000 + po_count - 1 > 32767:
            raise CommandError("Too many program outcomes.")

        self.stdout.write("Generating test data...")

        first_names = [
            "Alex", "Jordan", "Taylor", "Morgan", "Casey",
            "Jamie", "Riley", "Avery", "Cameron", "Drew"
        ]
        last_names = [
            "Smith", "Brown", "Wilson", "Taylor", "Clark",
            "Lewis", "Walker", "Hall", "Young", "King"
        ]

        students = []

        for i in range(student_count):
            student, _ = Student.objects.get_or_create(
                student_number=f"TEST{i + 1:06d}",
                defaults={
                    "first_name": first_names[i % len(first_names)],
                    "last_name": last_names[i % len(last_names)],
                    "email": f"test.student{i + 1:06d}@example.com",
                },
            )
            students.append(student)

        courses = []

        for i in range(course_count):
            course, _ = Course.objects.get_or_create(
                course_code=f"TST{i + 1:03d}",
                defaults={
                    "course_name": f"Test Course {i + 1:03d}",
                    "semester": "Fall 2026",
                },
            )
            courses.append(course)

        program_outcomes = []

        for i in range(po_count):
            po, _ = ProgramOutcome.objects.get_or_create(
                code=9000 + i,
                defaults={
                    "description": f"Test program outcome {i + 1}"
                },
            )
            program_outcomes.append(po)

        learning_outcomes = {}

        for course in courses:
            learning_outcomes[course.id] = []

            for i in range(lo_count):
                lo, _ = LearningOutcome.objects.get_or_create(
                    course=course,
                    code=f"TLO{i + 1:02d}",
                    defaults={
                        "description": f"Test learning outcome {i + 1}"
                    },
                )
                learning_outcomes[course.id].append(lo)

                for po in program_outcomes:
                    LearningOutcomeProgramOutcome.objects.get_or_create(
                        learning_outcome=lo,
                        program_outcome=po,
                        defaults={"weight": 3},
                    )

        assessments = {}

        for course in courses:
            assessments[course.id] = []

            assessment_data = [
                ("Midterm", 30.0),
                ("Project", 30.0),
                ("Final", 40.0),
            ]

            for name, weight in assessment_data:
                assessment, _ = Assessment.objects.get_or_create(
                    course=course,
                    name=name,
                    defaults={"weight": weight},
                )
                assessments[course.id].append(assessment)

                course_los = learning_outcomes[course.id]
                lo_weight = 1.0 / len(course_los)

                for lo in course_los:
                    AssessmentLearningOutcome.objects.get_or_create(
                        assessment=assessment,
                        learning_outcome=lo,
                        defaults={"weight": lo_weight},
                    )

        enrollment_total = 0
        grade_total = 0

        for student_index, student in enumerate(students):
            for offset in range(enrollment_count):
                course_index = (student_index + offset) % len(courses)
                course = courses[course_index]

                enrollment, _ = Enrollment.objects.get_or_create(
                    student=student,
                    course=course,
                )
                enrollment_total += 1

                for assessment_index, assessment in enumerate(
                    assessments[course.id]
                ):
                    score = float(
                        55 + (
                            student_index * 7
                            + course_index * 11
                            + assessment_index * 13
                        ) % 46
                    )

                    _, created = Grade.objects.get_or_create(
                        enrollment=enrollment,
                        assessment=assessment,
                        defaults={"score": score},
                    )

                    if created:
                        grade_total += 1

        self.stdout.write(
            self.style.SUCCESS(
                "Test data generation completed successfully!"
            )
        )
        self.stdout.write(f"Students processed: {len(students)}")
        self.stdout.write(f"Courses processed: {len(courses)}")
        self.stdout.write(f"Enrollments processed: {enrollment_total}")
        self.stdout.write(f"New grades created: {grade_total}")
