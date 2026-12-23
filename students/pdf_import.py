import re

from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils.translation import gettext as _
from pypdf import PdfReader

from .models import ProgramOutcome


MAX_PDF_SIZE = 5 * 1024 * 1024
MAX_PDF_PAGES = 30


def import_program_outcomes_from_pdf(pdf_file):

    if pdf_file.size > MAX_PDF_SIZE:
        raise ValidationError(
            _("The PDF must be no larger than 5 MB.")
        )

    try:
        reader = PdfReader(pdf_file)

        if reader.is_encrypted:
            raise ValidationError(
                _("Password-protected PDFs are not supported.")
            )

        if len(reader.pages) > MAX_PDF_PAGES:
            raise ValidationError(
                _("The PDF must contain at most 30 pages.")
            )

        text = "\n".join(
            page.extract_text() or ""
            for page in reader.pages
        )

    except ValidationError:
        raise

    except Exception:
        raise ValidationError(
            _("The PDF could not be read.")
        )

    pattern = (
    r"(?im)^[ \t]*(?:PO|PÇ)[ \t]*(\d+)"
    r"(?=$|[ \t:.)-])"
    r"[ \t]*[:.)-]?[ \t]*(.*?)"
    r"(?=^[ \t]*(?:PO|PÇ)[ \t]*\d+|\Z)"
)

    matches = re.findall(pattern, text, re.DOTALL)

    if not matches:
        raise ValidationError(
            _("No program outcomes found in the PDF.")
        )

    seen_codes = set()
    created_count = 0
    skipped_count = 0

    with transaction.atomic():

        for code, description in matches:

            code = int(code)
            description = " ".join(description.split())

            if not 1 <= code <= 32767:
                raise ValidationError(
                    _("Invalid program outcome code.")
                )

            if not description:
                raise ValidationError(
                    _("Program outcome description is missing.")
                )

            if code in seen_codes:
                raise ValidationError(
                    _("Duplicate program outcome code in the PDF.")
                )

            seen_codes.add(code)

            outcome, created = ProgramOutcome.objects.get_or_create(
                code=code,
                defaults={"description": description}
            )

            if created:
                created_count += 1

            elif " ".join(outcome.description.split()) == description:
                skipped_count += 1

            else:
                raise ValidationError(
                    _("A program outcome already exists with a different description.")
                )

    return created_count, skipped_count