from django.db import connections, transaction
from django.db.models.signals import post_save, post_delete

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


def refresh_course_po_report(using):
    connection = connections[using]

    if connection.vendor != "postgresql":
        return

    with connection.cursor() as cursor:
        cursor.execute(
            "REFRESH MATERIALIZED VIEW course_po_report_mv"
        )


def schedule_refresh(sender, using, **kwargs):
    if connections[using].vendor == "postgresql":
        transaction.on_commit(
            lambda: refresh_course_po_report(using),
            using=using,
        )


tracked_models = [
    Student,
    Course,
    Enrollment,
    Grade,
    Assessment,
    LearningOutcome,
    ProgramOutcome,
    AssessmentLearningOutcome,
    LearningOutcomeProgramOutcome,
]

for model in tracked_models:
    post_save.connect(
        schedule_refresh,
        sender=model,
        dispatch_uid=f"refresh_save_{model.__name__}",
    )

    post_delete.connect(
        schedule_refresh,
        sender=model,
        dispatch_uid=f"refresh_delete_{model.__name__}",
    )