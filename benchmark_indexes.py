import time

from django.db import connection
from students.models import (
    ProgramOutcome,
    LearningOutcomeProgramOutcome,
)


def benchmark_query():
    program_outcome = ProgramOutcome.objects.order_by("id").first()

    if program_outcome is None:
        print("No ProgramOutcome data found.")
        return

    iterations = 1000
    total_rows = 0

    start = time.perf_counter()

    for _ in range(iterations):
        results = list(
            LearningOutcomeProgramOutcome.objects.filter(
                program_outcome_id=program_outcome.id
            ).select_related("learning_outcome")
        )
        total_rows += len(results)

    elapsed = time.perf_counter() - start

    print("Database:", connection.vendor)
    print("Iterations:", iterations)
    print("Total rows processed:", total_rows)
    print(f"Total time: {elapsed:.6f} seconds")
    print(f"Average time: {elapsed / iterations * 1000:.6f} ms")


if __name__ == "__main__":
    benchmark_query()