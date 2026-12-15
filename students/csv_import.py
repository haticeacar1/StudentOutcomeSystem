import csv
import io

from django.db import transaction
from django.utils.translation import gettext as _

from .models import Enrollment, Grade


def import_grades_from_csv(csv_file, assessment):
    try:
        text = csv_file.read().decode('utf-8-sig')
    except UnicodeDecodeError:
        return 0, [_("The file must be saved as UTF-8 CSV.")]

    first_line = text.splitlines()[0] if text.strip() else ''
    delimiter = ';' if ';' in first_line else ','

    reader = csv.DictReader(io.StringIO(text), delimiter=delimiter)
    columns = [name.strip() for name in (reader.fieldnames or [])]

    if 'student_number' not in columns or 'score' not in columns:
        return 0, [_("The first row must contain the columns: student_number,score")]

    reader.fieldnames = columns

    rows = []
    errors = []
    seen = set()

    for line_number, row in enumerate(reader, start=2):
        student_number = (row.get('student_number') or '').strip()
        score_text = (row.get('score') or '').strip().replace(',', '.')

        if not student_number and not score_text:
            continue

        if student_number in seen:
            errors.append(
                _("Row %(row)s: student %(student)s appears more than once.") % {
                    'row': line_number,
                    'student': student_number,
                }
            )
            continue
        seen.add(student_number)

        try:
            score = float(score_text)
        except ValueError:
            errors.append(
                _("Row %(row)s: '%(score)s' is not a valid score.") % {
                    'row': line_number,
                    'score': score_text,
                }
            )
            continue

        if score < 0 or score > 100:
            errors.append(
                _("Row %(row)s: score must be between 0 and 100.") % {
                    'row': line_number,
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
                    'row': line_number,
                    'student': student_number,
                    'course': assessment.course.course_code,
                }
            )
            continue

        rows.append((enrollment, score))

    if not rows and not errors:
        errors.append(_("The file has no grade rows."))

    if errors:
        return 0, errors

    with transaction.atomic():
        for enrollment, score in rows:
            Grade.objects.update_or_create(
                enrollment=enrollment,
                assessment=assessment,
                defaults={'score': score}
            )

    return len(rows), []
