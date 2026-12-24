import os

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.core.management.base import BaseCommand, CommandError
from django.db import connection, transaction

from students.models import (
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
from students.permissions import INSTRUCTOR


User = get_user_model()

INSTRUCTOR2_USERNAME = "demo_instructor2"
ORIGINAL_INSTRUCTOR_USERNAME = "demo_instructor"
ORIGINAL_COURSE_CODES = ("CSE 301", "CSE 311", "CSE 321", "CSE 331")

NEW_COURSES = (
    {
        "course_code": "CSE 102",
        "aliases": ("CSE 102", "CSE102"),
        "course_name": "Programming Practice",
        "semester": "Fall 2026",
        "score_key": 5,
        "learning_outcomes": (
            (
                "DEMO-LO1",
                "Apply programming fundamentals to implement correct and readable solutions.",
            ),
            (
                "DEMO-LO2",
                "Analyze computational problems and design algorithmic solutions.",
            ),
            (
                "DEMO-LO3",
                "Debug programs systematically and verify behavior with tests.",
            ),
            (
                "DEMO-LO4",
                "Develop practical software using structured implementation practices.",
            ),
        ),
        "lo_po_weights": {
            "DEMO-LO1": ((2, 4), (4, 5)),
            "DEMO-LO2": ((2, 5), (4, 4)),
            "DEMO-LO3": ((4, 4), (5, 3)),
            "DEMO-LO4": ((3, 5), (10, 3)),
        },
    },
    {
        "course_code": "MAT 112",
        "aliases": ("MAT 112", "MAT112"),
        "course_name": "Calculus II",
        "semester": "Fall 2026",
        "score_key": 8,
        "learning_outcomes": (
            (
                "DEMO-LO1",
                "Apply integration techniques to evaluate definite and indefinite integrals.",
            ),
            (
                "DEMO-LO2",
                "Use applications of integration to solve geometric and physical problems.",
            ),
            (
                "DEMO-LO3",
                "Analyze sequences and series for convergence and approximation.",
            ),
            (
                "DEMO-LO4",
                "Solve mathematical problems by selecting and justifying suitable methods.",
            ),
        ),
        "lo_po_weights": {
            "DEMO-LO1": ((1, 5), (2, 4)),
            "DEMO-LO2": ((1, 4), (2, 5)),
            "DEMO-LO3": ((1, 5), (2, 3)),
            "DEMO-LO4": ((2, 5), (4, 4)),
        },
    },
)

ASSESSMENTS = (
    ("Midterm", 30.0),
    ("Project", 30.0),
    ("Final", 40.0),
)

ASSESSMENT_LO_WEIGHTS = {
    "Midterm": (("DEMO-LO1", 0.6), ("DEMO-LO2", 0.4)),
    "Project": (("DEMO-LO2", 0.3), ("DEMO-LO3", 0.4), ("DEMO-LO4", 0.3)),
    "Final": (
        ("DEMO-LO1", 0.2),
        ("DEMO-LO2", 0.3),
        ("DEMO-LO3", 0.3),
        ("DEMO-LO4", 0.2),
    ),
}


def demo_score(student_index, course_key, assessment_index):
    """Return a deterministic illustrative score between 0 and 100."""
    raw = 41 + (
        student_index * 11
        + course_key * 17
        + assessment_index * 19
    ) % 58
    return float(raw)


class Command(BaseCommand):
    help = (
        "Create the second demo instructor and populate CSE 102 and MAT 112 "
        "without changing existing academic records."
    )

    def handle(self, *args, **options):
        with transaction.atomic():
            instructor2 = self._get_or_create_instructor2()
            original_instructor = self._get_original_instructor()
            self._assert_original_assignments(original_instructor)

            students = list(Student.objects.order_by("student_number", "id"))
            if not students:
                raise CommandError("No existing students were found to enroll.")

            program_outcomes = {
                po.code: po for po in ProgramOutcome.objects.all()
            }
            if len(program_outcomes) < 11:
                raise CommandError(
                    "Expected the existing Program Outcomes to already be present."
                )

            created_courses = []
            for course_spec in NEW_COURSES:
                course = self._get_or_create_course(course_spec)
                self._assign_exclusively(course, instructor2, original_instructor)
                self._populate_course(
                    course,
                    course_spec,
                    students,
                    program_outcomes,
                )
                created_courses.append(course)

            self._assert_original_assignments(original_instructor)
            self._assert_exclusive_assignments(instructor2, created_courses)

        self._refresh_materialized_view()

        self.stdout.write(
            self.style.SUCCESS(
                "Second instructor demo data is ready."
            )
        )
        self.stdout.write(f"Instructor: {INSTRUCTOR2_USERNAME}")
        self.stdout.write(
            "Courses: " + ", ".join(course.course_code for course in created_courses)
        )
        self.stdout.write(f"Students enrolled: {len(students)}")

    def _get_or_create_instructor2(self):
        instructor_group, _ = Group.objects.get_or_create(name=INSTRUCTOR)
        user = User.objects.filter(username=INSTRUCTOR2_USERNAME).first()

        if user is None:
            password = os.environ.get("DEMO_INSTRUCTOR2_PASSWORD")
            if not password:
                raise CommandError(
                    "Set DEMO_INSTRUCTOR2_PASSWORD before creating demo_instructor2."
                )
            user = User.objects.create_user(
                username=INSTRUCTOR2_USERNAME,
                password=password,
                first_name="Selin",
                last_name="Arslan",
            )
            user.groups.add(instructor_group)
            return user

        if user.is_superuser or not user.groups.filter(name=INSTRUCTOR).exists():
            raise CommandError(
                "demo_instructor2 already exists with a different role assignment."
            )

        return user

    def _get_original_instructor(self):
        try:
            return User.objects.get(username=ORIGINAL_INSTRUCTOR_USERNAME)
        except User.DoesNotExist as exc:
            raise CommandError(
                "demo_instructor was not found; original assignments cannot be verified."
            ) from exc

    def _assert_original_assignments(self, original_instructor):
        assigned = set(
            Course.objects.filter(instructors=original_instructor).values_list(
                "course_code",
                flat=True,
            )
        )
        expected = set(ORIGINAL_COURSE_CODES)
        if assigned != expected:
            raise CommandError(
                "demo_instructor course assignments are not the expected original four courses."
            )

        instructor2 = User.objects.filter(username=INSTRUCTOR2_USERNAME).first()
        if instructor2 and Course.objects.filter(
            course_code__in=ORIGINAL_COURSE_CODES,
            instructors=instructor2,
        ).exists():
            raise CommandError(
                "demo_instructor2 must not be assigned to the original four courses."
            )

    def _get_or_create_course(self, course_spec):
        matches = list(
            Course.objects.filter(course_code__in=course_spec["aliases"])
        )
        if len(matches) > 1:
            raise CommandError(
                f"Multiple existing courses match {course_spec['course_code']}."
            )
        if matches:
            course = matches[0]
            if course.course_code != course_spec["course_code"]:
                raise CommandError(
                    f"Course code {course.course_code} already exists; refusing to overwrite it."
                )
            return course

        return Course.objects.create(
            course_code=course_spec["course_code"],
            course_name=course_spec["course_name"],
            semester=course_spec["semester"],
        )

    def _assign_exclusively(self, course, instructor2, original_instructor):
        other_instructors = course.instructors.exclude(pk=instructor2.pk)
        if other_instructors.exists():
            raise CommandError(
                f"{course.course_code} is already assigned to another instructor."
            )
        if course.instructors.filter(pk=original_instructor.pk).exists():
            raise CommandError(
                f"{course.course_code} must not be assigned to demo_instructor."
            )
        course.instructors.add(instructor2)

    def _populate_course(self, course, course_spec, students, program_outcomes):
        learning_outcomes = {}
        for code, description in course_spec["learning_outcomes"]:
            outcome, _ = LearningOutcome.objects.get_or_create(
                course=course,
                code=code,
                defaults={"description": description},
            )
            learning_outcomes[code] = outcome

            for po_code, weight in course_spec["lo_po_weights"][code]:
                program_outcome = program_outcomes.get(po_code)
                if program_outcome is None:
                    raise CommandError(f"Program Outcome PO{po_code} is missing.")
                LearningOutcomeProgramOutcome.objects.get_or_create(
                    learning_outcome=outcome,
                    program_outcome=program_outcome,
                    defaults={"weight": weight},
                )

        assessments = {}
        for name, weight in ASSESSMENTS:
            assessment, _ = Assessment.objects.get_or_create(
                course=course,
                name=name,
                defaults={"weight": weight},
            )
            assessments[name] = assessment

            for lo_code, lo_weight in ASSESSMENT_LO_WEIGHTS[name]:
                AssessmentLearningOutcome.objects.get_or_create(
                    assessment=assessment,
                    learning_outcome=learning_outcomes[lo_code],
                    defaults={"weight": lo_weight},
                )

        for student_index, student in enumerate(students):
            enrollment, _ = Enrollment.objects.get_or_create(
                student=student,
                course=course,
            )
            for assessment_index, (name, _) in enumerate(ASSESSMENTS):
                Grade.objects.get_or_create(
                    enrollment=enrollment,
                    assessment=assessments[name],
                    defaults={
                        "score": demo_score(
                            student_index,
                            course_spec["score_key"],
                            assessment_index,
                        )
                    },
                )

    def _assert_exclusive_assignments(self, instructor2, new_courses):
        assigned = set(
            Course.objects.filter(instructors=instructor2).values_list(
                "course_code",
                flat=True,
            )
        )
        expected = {course.course_code for course in new_courses}
        if assigned != expected:
            raise CommandError(
                "demo_instructor2 assignments are not limited to the two new courses."
            )

    def _refresh_materialized_view(self):
        if connection.vendor != "postgresql":
            return

        with connection.cursor() as cursor:
            cursor.execute("REFRESH MATERIALIZED VIEW course_po_report_mv")
