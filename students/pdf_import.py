import re

from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils.translation import gettext as _
from pypdf import PdfReader

from .models import ProgramOutcome


MAX_PDF_SIZE = 5 * 1024 * 1024
MAX_PDF_PAGES = 30

PREFIX_PATTERN = re.compile(
    r"(?im)^[ \t]*(?:PO|PÇ|PY|P\.O\.|Program Outcome|Program Outcomes|"
    r"Program Çıktısı|Program Ciktisi|Program Yeterliliği|"
    r"Program Yeterliligi)[ \t]*(\d+)"
    r"(?=$|[ \t:.)-])"
    r"[ \t]*[:.)-]?[ \t]*(.*?)"
    r"(?=^[ \t]*(?:PO|PÇ|PY|P\.O\.|Program Outcome|Program Outcomes|"
    r"Program Çıktısı|Program Ciktisi|Program Yeterliliği|"
    r"Program Yeterliligi)[ \t]*\d+|\Z)",
    re.DOTALL,
)

OBS_HEADER_PATTERN = re.compile(
    r"(?i)("
    r"program learning outcomes|"
    r"program yeterlikleri|"
    r"program yeterlilikleri|"
    r"program öğrenme çıktıları|"
    r"program ogrenme ciktilari|"
    r"program çıktıları|"
    r"program ciktilari"
    r")"
)

OBS_NUMBERED_PATTERN = re.compile(
    r"(?im)^[ \t]*(\d{1,2})(?:[ \t]+|[ \t]*$)\s*(.*?)"
    r"(?=^[ \t]*\d{1,2}(?:[ \t]+|[ \t]*$)|\Z)",
    re.DOTALL,
)


def _normalize_obs_numbered_text(text):
    lines = text.splitlines()
    normalized = []
    index = 0

    while index < len(lines):
        stripped = lines[index].strip()
        if (
            re.fullmatch(r"\d{1,2}", stripped)
            and index + 1 < len(lines)
        ):
            next_line = lines[index + 1].strip()
            if next_line and not re.fullmatch(r"\d{1,2}", next_line):
                normalized.append(f"{stripped} {next_line}")
                index += 2
                continue
        normalized.append(lines[index])
        index += 1

    return "\n".join(normalized)


def extract_program_outcomes_from_text(text):
    matches = PREFIX_PATTERN.findall(text)
    if matches:
        return matches

    if not OBS_HEADER_PATTERN.search(text):
        return []

    numbered_text = _normalize_obs_numbered_text(text)
    matches = []
    for code, description in OBS_NUMBERED_PATTERN.findall(numbered_text):
        description = " ".join(description.split())
        if not description:
            continue
        if description.lower().startswith("program learning outcomes"):
            continue
        if description.lower().startswith("program öğrenme çıktıları"):
            continue
        matches.append((code, description))
    return matches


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

    matches = extract_program_outcomes_from_text(text)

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
