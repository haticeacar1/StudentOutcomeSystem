from unittest.mock import patch

from django.contrib.auth.models import User, Group
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase
from django.urls import reverse
from django.utils import translation

from .csv_import import import_grades_from_csv
from .models import Student, Course, Enrollment, Assessment, Grade


def make_csv(text):
    return SimpleUploadedFile(
        "grades.csv",
        text.encode("utf-8"),
        content_type="text/csv"
    )


class CSVGradeImportTests(TestCase):

    def setUp(self):
        self.course = Course.objects.create(
            course_code="CSE311",
            course_name="Software Engineering",
            semester="Fall"
        )
        self.assessment = Assessment.objects.create(
            course=self.course,
            name="Midterm",
            weight=60
        )

        self.elif_student = Student.objects.create(
            student_number="1001",
            first_name="Elif",
            last_name="Yilmaz",
            email="elif@example.com"
        )
        self.can_student = Student.objects.create(
            student_number="1002",
            first_name="Can",
            last_name="Demir",
            email="can@example.com"
        )

        Enrollment.objects.create(student=self.elif_student, course=self.course)
        Enrollment.objects.create(student=self.can_student, course=self.course)

    def test_valid_file_saves_all_grades(self):
        csv_file = make_csv("student_number,score\n1001,90\n1002,75\n")

        saved_count, errors = import_grades_from_csv(csv_file, self.assessment)

        self.assertEqual(saved_count, 2)
        self.assertEqual(errors, [])
        self.assertEqual(Grade.objects.count(), 2)

    def test_one_bad_row_saves_nothing(self):
        csv_file = make_csv("student_number,score\n1001,90\n9999,50\n")

        with translation.override("en"):
            saved_count, errors = import_grades_from_csv(csv_file, self.assessment)

        self.assertEqual(saved_count, 0)
        self.assertIn("Row 3", errors[0])
        self.assertEqual(Grade.objects.count(), 0)

    def test_score_out_of_range_is_rejected(self):
        csv_file = make_csv("student_number,score\n1001,150\n")

        with translation.override("en"):
            saved_count, errors = import_grades_from_csv(csv_file, self.assessment)

        self.assertEqual(saved_count, 0)
        self.assertIn("between 0 and 100", errors[0])

    def test_turkish_excel_format_is_accepted(self):
        csv_file = make_csv("student_number;score\n1001;72,5\n")

        saved_count, errors = import_grades_from_csv(csv_file, self.assessment)

        self.assertEqual(saved_count, 1)
        self.assertEqual(Grade.objects.get().score, 72.5)

    def test_uploading_again_updates_existing_grade(self):
        import_grades_from_csv(
            make_csv("student_number,score\n1001,60\n"),
            self.assessment
        )
        import_grades_from_csv(
            make_csv("student_number,score\n1001,85\n"),
            self.assessment
        )

        self.assertEqual(Grade.objects.count(), 1)
        self.assertEqual(Grade.objects.get().score, 85)

    def test_upload_page_saves_grades_and_redirects(self):
        user = User.objects.create_user(
            username="teacher",
            password="test-pass-123"
        )

        instructor_group = Group.objects.get(name="Instructor")
        user.groups.add(instructor_group)

        self.course.instructors.add(user)

        self.client.force_login(user)

        response = self.client.post(reverse("grade_csv_upload"), {
            "assessment": self.assessment.pk,
            "csv_file": make_csv("student_number,score\n1001,90\n"),
        })

        self.assertRedirects(response, reverse("grade_list"))
        self.assertEqual(Grade.objects.count(), 1)

    def test_non_finite_scores_are_rejected(self):
        for value in ("nan", "NaN", "NAN", "inf", "-inf", "Infinity"):
            with self.subTest(value=value):
                csv_file = make_csv(f"student_number,score\n1001,{value}\n")

                saved_count, errors = import_grades_from_csv(
                    csv_file,
                    self.assessment
                )

                self.assertEqual(saved_count, 0)
                self.assertTrue(errors)
                self.assertEqual(Grade.objects.count(), 0)

    def test_nan_row_does_not_save_other_valid_rows(self):
        csv_file = make_csv("student_number,score\n1001,90\n1002,nan\n")

        with translation.override("en"):
            saved_count, errors = import_grades_from_csv(csv_file, self.assessment)

        self.assertEqual(saved_count, 0)
        self.assertIn("between 0 and 100", errors[0])
        self.assertEqual(Grade.objects.count(), 0)

    def test_oversized_csv_field_is_handled_without_saving(self):
        Grade.objects.create(
            enrollment=Enrollment.objects.get(student=self.elif_student),
            assessment=self.assessment,
            score=55
        )
        csv_file = make_csv(
            "student_number,score\n" + ("A" * 200000) + ",90\n"
        )

        saved_count, errors = import_grades_from_csv(csv_file, self.assessment)

        self.assertEqual(saved_count, 0)
        self.assertTrue(errors)
        self.assertEqual(Grade.objects.count(), 1)
        self.assertEqual(Grade.objects.get().score, 55)

    def test_malformed_csv_is_handled_without_saving(self):
        csv_file = make_csv('student_number,score\n"1001,90\n')

        saved_count, errors = import_grades_from_csv(csv_file, self.assessment)

        self.assertEqual(saved_count, 0)
        self.assertTrue(errors)
        self.assertEqual(Grade.objects.count(), 0)

    def test_failed_write_rolls_back_all_imported_grades(self):
        import_grades_from_csv(
            make_csv("student_number,score\n1001,60\n"),
            self.assessment
        )
        original = list(
            Grade.objects.values_list("enrollment__student__student_number", "score")
        )
        real_update_or_create = Grade.objects.update_or_create
        call_count = {"value": 0}

        def flaky_update_or_create(*args, **kwargs):
            call_count["value"] += 1
            if call_count["value"] == 2:
                raise RuntimeError("simulated write failure")
            return real_update_or_create(*args, **kwargs)

        with patch.object(
            Grade.objects,
            "update_or_create",
            side_effect=flaky_update_or_create
        ):
            with self.assertRaises(RuntimeError):
                import_grades_from_csv(
                    make_csv("student_number,score\n1001,90\n1002,80\n"),
                    self.assessment
                )

        self.assertEqual(
            list(
                Grade.objects.values_list(
                    "enrollment__student__student_number",
                    "score"
                )
            ),
            original
        )

    def test_upload_page_rejects_nan_without_saving(self):
        user = User.objects.create_user(
            username="csv_admin",
            password="test-pass-123"
        )
        admin_group = Group.objects.get(name="Admin")
        user.groups.add(admin_group)
        self.client.force_login(user)

        response = self.client.post(reverse("grade_csv_upload"), {
            "assessment": self.assessment.pk,
            "csv_file": make_csv("student_number,score\n1001,nan\n"),
        })

        self.assertEqual(response.status_code, 200)
        self.assertEqual(Grade.objects.count(), 0)

    def test_upload_page_handles_oversized_csv_field(self):
        user = User.objects.create_user(
            username="csv_admin_long",
            password="test-pass-123"
        )
        admin_group = Group.objects.get(name="Admin")
        user.groups.add(admin_group)
        self.client.force_login(user)

        response = self.client.post(reverse("grade_csv_upload"), {
            "assessment": self.assessment.pk,
            "csv_file": make_csv(
                "student_number,score\n" + ("B" * 200000) + ",90\n"
            ),
        })

        self.assertEqual(response.status_code, 200)
        self.assertEqual(Grade.objects.count(), 0)