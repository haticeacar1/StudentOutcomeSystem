
import time
import statistics

from django.db import connection
from students.models import ProgramOutcome


def benchmark_query():
    if connection.vendor != "sqlite":
        print("This benchmark is designed for SQLite.")
        return

    program_outcome = ProgramOutcome.objects.order_by("id").first()

    if program_outcome is None:
        print("No ProgramOutcome data found.")
        return

    table = "students_learningoutcomeprogramoutcome"
    outcome_id = program_outcome.id
    iterations = 5000
    repeats = 5

    indexed_sql = f"""
        SELECT id
       FROM {table} INDEXED BY po_lo_lookup_idx
WHERE program_outcome_id = %s
    """

    no_index_sql = f"""
        SELECT id
        FROM {table} NOT INDEXED
        WHERE program_outcome_id = %s
    """

    def measure(sql):
        times = []

        with connection.cursor() as cursor:
            for _ in range(repeats):
                start = time.perf_counter()

                for _ in range(iterations):
                    cursor.execute(sql, [outcome_id])
                    cursor.fetchall()

                times.append(time.perf_counter() - start)

        return statistics.median(times)

    indexed_time = measure(indexed_sql)
    no_index_time = measure(no_index_sql)

    print("Database:", connection.vendor)
    print("Iterations per test:", iterations)
    print("Repeated tests:", repeats)
    print(f"With index: {indexed_time:.6f} seconds")
    print(f"Without index: {no_index_time:.6f} seconds")

    if indexed_time < no_index_time:
        improvement = (
            (no_index_time - indexed_time) / no_index_time
        ) * 100
        print(f"Measured improvement: {improvement:.2f}%")
    else:
        print("No measurable speed improvement with this dataset.")

    with connection.cursor() as cursor:
        cursor.execute(
            f"EXPLAIN QUERY PLAN {indexed_sql}",
            [outcome_id],
        )
        print("Indexed query plan:", cursor.fetchall())

        cursor.execute(
            f"EXPLAIN QUERY PLAN {no_index_sql}",
            [outcome_id],
        )
        print("Without-index query plan:", cursor.fetchall())


if __name__ == "__main__":
    benchmark_query()
