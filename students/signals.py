from contextlib import contextmanager
from contextvars import ContextVar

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


_refresh_suppressed = ContextVar(
    "course_po_refresh_suppressed",
    default=False,
)


def refresh_course_po_report(using):
    connection = connections[using]

    if connection.vendor != "postgresql":
        return

    with connection.cursor() as cursor:
        cursor.execute(
            "REFRESH MATERIALIZED VIEW course_po_report_mv"
        )


def schedule_course_po_refresh(using):
    if connections[using].vendor != "postgresql":
        return

    transaction.on_commit(
        lambda db_alias=using: refresh_course_po_report(db_alias),
        using=using,
    )


@contextmanager
def suppress_course_po_refresh():
    """Skip per-row materialized-view refreshes during a bulk write."""
    token = _refresh_suppressed.set(True)
    try:
        yield
    finally:
        _refresh_suppressed.reset(token)


def schedule_refresh(sender, using, **kwargs):
    if _refresh_suppressed.get():
        return

    schedule_course_po_refresh(using)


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
