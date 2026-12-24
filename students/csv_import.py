import csv
import io
import math

from django.db import connections, router, transaction
from django.utils.translation import gettext as _

from .models import Enrollment, Grade, Student
from .signals import (
    refresh_course_po_report,
    suppress_course_po_refresh,
)


MAX_SCORE_TEXT_LENGTH = 32
MAX_STUDENT_NUMBER_LENGTH = Student._meta.get_field("student_number").max_length


def _csv_read_error():
    return 0, [_("The CSV file could not be read. Check that it is a valid CSV file.")]


def import_grades_from_csv(csv_file, assessment):
    try:
        raw = csv_file.read()
        text = raw.decode("utf-8-sig") if isinstance(raw, bytes) else raw
    except UnicodeDecodeError:
        return 0, [_("The file must be saved as UTF-8 CSV.")]

    first_line = text.splitlines()[0] if text.strip() else ""
    delimiter = ";" if ";" in first_line else ","

    try:
        reader = csv.DictReader(io.StringIO(text), delimiter=delimiter)
        columns = [name.strip() for name in (reader.fieldnames or [])]
    except csv.Error:
        return _csv_read_error()

    if "student_number" not in columns or "score" not in columns:
        return 0, [_("The first row must contain the columns: student_number,score")]

    reader.fieldnames = columns

    rows = []
    errors = []
    seen = set()

    try:
        parsed_rows = list(enumerate(reader, start=2))
    except csv.Error:
        return _csv_read_error()

    for line_number, row in parsed_rows:
        student_number = (row.get("student_number") or "").strip()
        score_text = (row.get("score") or "").strip().replace(",", ".")

        if not student_number and not score_text:
            continue

        if len(student_number) > MAX_STUDENT_NUMBER_LENGTH:
            errors.append(
                _("Row %(row)s: student number is too long.") % {
                    "row": line_number,
                }
            )
            continue

        if student_number in seen:
            errors.append(
                _("Row %(row)s: student %(student)s appears more than once.") % {
                    "row": line_number,
                    "student": student_number,
                }
            )
            continue
        seen.add(student_number)

        if len(score_text) > MAX_SCORE_TEXT_LENGTH:
            errors.append(
                _("Row %(row)s: '%(score)s' is not a valid score.") % {
                    "row": line_number,
                    "score": score_text[:MAX_SCORE_TEXT_LENGTH],
                }
            )
            continue

        try:
            score = float(score_text)
        except ValueError:
            errors.append(
                _("Row %(row)s: '%(score)s' is not a valid score.") % {
                    "row": line_number,
                    "score": score_text,
                }
            )
            continue

        if not math.isfinite(score) or score < 0 or score > 100:
            errors.append(
                _("Row %(row)s: score must be between 0 and 100.") % {
                    "row": line_number,
                }
            )
            continue

        enrollment = Enrollment.objects.filter(
            student__student_number=student_number,
            course=assessment.course
        ).first()

        if enrollment is None:
            errors.append(
                _("Row %(row)s: student %(student)s is not enrolled in %(course)s.") % {
                    "row": line_number,
                    "student": student_number,
                    "course": assessment.course.course_code,
                }
            )
            continue

        rows.append((enrollment, score))

    if not rows and not errors:
        errors.append(_("The file has no grade rows."))

    if errors:
        return 0, errors

    using = router.db_for_write(Grade)

    with transaction.atomic(using=using):
        with suppress_course_po_refresh():
            for enrollment, score in rows:
                Grade.objects.update_or_create(
                    enrollment=enrollment,
                    assessment=assessment,
                    defaults={"score": score}
                )

        if connections[using].vendor == "postgresql":
            transaction.on_commit(
                lambda db_alias=using: refresh_course_po_report(db_alias),
                using=using,
            )

    return len(rows), []
