from unittest.mock import patch

from django.test import TestCase
from django.contrib.auth.models import User, Group
from django.core.files.uploadedfile import SimpleUploadedFile
from django.core.exceptions import ValidationError
from django.urls import reverse

from .models import ProgramOutcome
from .pdf_import import import_program_outcomes_from_pdf


class ProgramOutcomePDFImportTests(TestCase):

    @patch("students.pdf_import.PdfReader")
    def test_valid_pdf_import(self, mock_reader):

        reader = mock_reader.return_value
        reader.is_encrypted = False

        reader.pages = [
            mock_reader.return_value
        ]

        reader.extract_text.return_value = (
            "PO1: Engineering knowledge\n"
            "PO2: Problem solving"
        )

        pdf_file = SimpleUploadedFile(
            "outcomes.pdf", b"test"
        )

        created, skipped = import_program_outcomes_from_pdf(
            pdf_file
        )

        self.assertEqual(created, 2)
        self.assertEqual(skipped, 0)
        self.assertEqual(ProgramOutcome.objects.count(), 2)


    @patch("students.pdf_import.PdfReader")
    def test_duplicate_import(self, mock_reader):

        reader = mock_reader.return_value
        reader.is_encrypted = False
        reader.pages = [reader]

        reader.extract_text.return_value = (
            "PO1: Engineering knowledge"
        )

        pdf_file = SimpleUploadedFile(
            "outcomes.pdf", b"test"
        )

        import_program_outcomes_from_pdf(pdf_file)

        created, skipped = import_program_outcomes_from_pdf(
            pdf_file
        )

        self.assertEqual(created, 0)
        self.assertEqual(skipped, 1)
        self.assertEqual(ProgramOutcome.objects.count(), 1)


    @patch("students.pdf_import.PdfReader")
    def test_missing_description(self, mock_reader):

        reader = mock_reader.return_value
        reader.is_encrypted = False
        reader.pages = [reader]
        reader.extract_text.return_value = (
            "PO1:\nPO2: Problem solving"
        )

        pdf_file = SimpleUploadedFile(
            "outcomes.pdf", b"test"
        )

        with self.assertRaises(ValidationError):
            import_program_outcomes_from_pdf(pdf_file)

        self.assertEqual(ProgramOutcome.objects.count(), 0)


class ProgramOutcomePDFPermissionTests(TestCase):

    def test_department_head_access(self):

        user = User.objects.create_user(
            username="department_head_test"
        )

        group, _ = Group.objects.get_or_create(
            name="Department Head"
        )

        user.groups.add(group)
        self.client.force_login(user)

        response = self.client.get(
            reverse("program_outcome_pdf_upload")
        )

        self.assertEqual(response.status_code, 200)


    def test_student_access_denied(self):

        user = User.objects.create_user(
            username="student_test"
        )

        group, _ = Group.objects.get_or_create(
            name="Student"
        )

        user.groups.add(group)
        self.client.force_login(user)

        response = self.client.get(
            reverse("program_outcome_pdf_upload")
        )

        self.assertEqual(response.status_code, 403)