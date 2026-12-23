import argparse
import os
import time

parser = argparse.ArgumentParser()
parser.add_argument("--course", required=True)
args = parser.parse_args()

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")

import django
django.setup()

from django.db import connection, reset_queries
from django.test.utils import CaptureQueriesContext

from students.models import (
    Course,
    Enrollment,
    LearningOutcomeProgramOutcome,
    ProgramOutcome,
)
from students.services import calculate_po_score


if connection.vendor != "postgresql":
    raise RuntimeError("PostgreSQL required")


def get_course(course_code):
    try:
        return Course.objects.get(course_code=course_code)
    except Course.DoesNotExist:
        compact_code = course_code.replace(" ", "")
        matches = [
            course
            for course in Course.objects.all()
            if course.course_code.replace(" ", "") == compact_code
        ]
        if len(matches) == 1:
            return matches[0]
        raise


course = get_course(args.course)


def old_method():
    enrollments = Enrollment.objects.filter(course=course)

    mappings = LearningOutcomeProgramOutcome.objects.filter(
        learning_outcome__course=course
    ).select_related("program_outcome")

    outcomes = {
        m.program_outcome_id: m.program_outcome
        for m in mappings
    }

    results = []

    for po in outcomes.values():
        scores = []

        for enrollment in enrollments:
            score = calculate_po_score(enrollment.id, po.id)

            if score is not None:
                scores.append(score)

        average = round(
            sum(scores) / len(scores), 2
        ) if scores else None

        results.append((po.id, len(scores), average))

    return sorted(results)


def new_method():
    with connection.cursor() as cursor:
        cursor.execute("""
            SELECT program_outcome_id,
                   student_count,
                   average_score
            FROM course_po_report_mv
            WHERE course_id = %s
            ORDER BY program_outcome_id
        """, [course.id])

        rows = cursor.fetchall()

    outcomes = ProgramOutcome.objects.in_bulk(
        [row[0] for row in rows]
    )

    return [
        (po_id, count, float(avg) if avg is not None else None)
        for po_id, count, avg in rows
        if po_id in outcomes
    ]


def benchmark(method, repetitions=100):
    method()

    start = time.perf_counter()

    for _ in range(repetitions):
        method()

    elapsed = time.perf_counter() - start

    reset_queries()

    with CaptureQueriesContext(connection) as queries:
        method()

    return elapsed / repetitions * 1000, len(queries)


old_result = old_method()
new_result = new_method()

print("Database:", connection.vendor)
print("Enrolled students:", Enrollment.objects.filter(course=course).count())
print("Old result:", old_result)
print("New result:", new_result)

assert old_result == new_result, "Results do not match!"

old_time, old_queries = benchmark(old_method)
new_time, new_queries = benchmark(new_method)

print("\n--- BENCHMARK RESULTS ---")
print(f"Old method: {old_time:.4f} ms")
print(f"Materialized view: {new_time:.4f} ms")
print(f"Old SQL queries: {old_queries}")
print(f"New SQL queries: {new_queries}")
print(f"Speedup: {old_time / new_time:.2f}x")
print(f"Time reduction: {(1 - new_time / old_time) * 100:.2f}%")