import os
import statistics
import time

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")

import django
django.setup()

from django.db import connection, transaction

from students.models import LearningOutcomeProgramOutcome, ProgramOutcome


INDEX_NAME = "po_lo_lookup_idx"
TABLE_NAME = "students_learningoutcomeprogramoutcome"
WARMUP_RUNS = 20
ROUNDS = 5
RUNS_PER_ROUND = 200

QUERY = f"""
    SELECT learning_outcome_id, weight
    FROM {TABLE_NAME}
    WHERE program_outcome_id = %s
    ORDER BY learning_outcome_id
"""


def require_postgresql():
    if connection.vendor != "postgresql":
        raise RuntimeError("PostgreSQL required")

    with connection.cursor() as cursor:
        cursor.execute("SELECT current_database()")
        database_name = cursor.fetchone()[0]

    if database_name != "student_outcome_db":
        raise RuntimeError(
            "Active database is not student_outcome_db; no benchmark was run."
        )


def fetch_dataset_size(program_outcome_id):
    with connection.cursor() as cursor:
        cursor.execute(f"SELECT COUNT(*) FROM {TABLE_NAME}")
        mapping_count = cursor.fetchone()[0]

        cursor.execute(
            f"""
            SELECT COUNT(*)
            FROM {TABLE_NAME}
            WHERE program_outcome_id = %s
            """,
            [program_outcome_id],
        )
        matching_count = cursor.fetchone()[0]

        cursor.execute(
            "SELECT pg_size_pretty(pg_relation_size(%s))",
            [TABLE_NAME],
        )
        table_size = cursor.fetchone()[0]

        cursor.execute(
            """
            SELECT indexname
            FROM pg_indexes
            WHERE tablename = %s
              AND indexname = %s
            """,
            [TABLE_NAME, INDEX_NAME],
        )
        index_exists = cursor.fetchone() is not None

    return {
        "mapping_count": mapping_count,
        "matching_count": matching_count,
        "table_size": table_size,
        "index_exists": index_exists,
    }


def apply_planner_settings(cursor, index_scans_enabled):
    enabled = "on" if index_scans_enabled else "off"
    cursor.execute("SET LOCAL enable_indexscan = %s" % enabled)
    cursor.execute("SET LOCAL enable_bitmapscan = %s" % enabled)
    cursor.execute("SET LOCAL enable_indexonlyscan = %s" % enabled)
    cursor.execute("SET LOCAL enable_seqscan = on")


def read_planner_settings(cursor):
    settings = {}
    for name in (
        "enable_indexscan",
        "enable_bitmapscan",
        "enable_indexonlyscan",
        "enable_seqscan",
    ):
        cursor.execute(f"SHOW {name}")
        settings[name] = cursor.fetchone()[0]
    return settings


def explain_query(cursor, program_outcome_id):
    cursor.execute(
        "EXPLAIN (ANALYZE, BUFFERS) " + QUERY,
        [program_outcome_id],
    )
    return [row[0] for row in cursor.fetchall()]


def detect_scan(plan_lines):
    plan_text = "\n".join(plan_lines)
    used_target_index = INDEX_NAME in plan_text

    if "Index Only Scan" in plan_text:
        scan_type = "Index Only Scan"
    elif "Index Scan" in plan_text:
        scan_type = "Index Scan"
    elif "Bitmap Index Scan" in plan_text or "Bitmap Heap Scan" in plan_text:
        scan_type = "Bitmap Scan"
    elif "Seq Scan" in plan_text:
        scan_type = "Seq Scan"
    else:
        scan_type = "Unknown"

    return scan_type, used_target_index


def measure_query(cursor, program_outcome_id):
    for _ in range(WARMUP_RUNS):
        cursor.execute(QUERY, [program_outcome_id])
        cursor.fetchall()

    round_medians = []
    all_times = []

    for _ in range(ROUNDS):
        round_times = []
        for _ in range(RUNS_PER_ROUND):
            start = time.perf_counter()
            cursor.execute(QUERY, [program_outcome_id])
            cursor.fetchall()
            round_times.append((time.perf_counter() - start) * 1000)
        round_medians.append(statistics.median(round_times))
        all_times.extend(round_times)

    return {
        "round_medians": round_medians,
        "median_ms": statistics.median(all_times),
    }


def run_comparison(program_outcome_id, index_scans_enabled):
    with transaction.atomic():
        with connection.cursor() as cursor:
            apply_planner_settings(cursor, index_scans_enabled)
            planner_settings = read_planner_settings(cursor)
            plan_lines = explain_query(cursor, program_outcome_id)
            scan_type, used_target_index = detect_scan(plan_lines)
            measurements = measure_query(cursor, program_outcome_id)

    return {
        "planner_settings": planner_settings,
        "plan_lines": plan_lines,
        "scan_type": scan_type,
        "used_target_index": used_target_index,
        **measurements,
    }


def print_plan(title, result):
    print(title)
    print("Planner settings:", result["planner_settings"])
    print("Detected scan type:", result["scan_type"])
    print(
        f"Uses {INDEX_NAME}:",
        "yes" if result["used_target_index"] else "no",
    )
    print("Query plan:")
    for line in result["plan_lines"]:
        print("   ", line)
    print(
        "Round medians (ms):",
        ", ".join(f"{value:.4f}" for value in result["round_medians"]),
    )
    print(f"Median execution time: {result['median_ms']:.4f} ms")
    print()


def benchmark():
    require_postgresql()

    program_outcome = (
        ProgramOutcome.objects.filter(code__gte=1, code__lte=11)
        .order_by("code")
        .first()
    )
    if program_outcome is None:
        program_outcome = ProgramOutcome.objects.order_by("id").first()
    if program_outcome is None:
        raise RuntimeError("No Program Outcome rows are available.")

    mapping_counts = {}
    for mapping in LearningOutcomeProgramOutcome.objects.all():
        mapping_counts[mapping.program_outcome_id] = (
            mapping_counts.get(mapping.program_outcome_id, 0) + 1
        )
    if mapping_counts:
        selected_po_id = max(mapping_counts, key=mapping_counts.get)
        program_outcome = ProgramOutcome.objects.get(id=selected_po_id)

    dataset = fetch_dataset_size(program_outcome.id)
    if not dataset["index_exists"]:
        raise RuntimeError(f"Index {INDEX_NAME} was not found.")

    print("Database:", connection.vendor)
    print("Index:", INDEX_NAME)
    print("Dataset size:")
    print("  LO-PO mappings:", dataset["mapping_count"])
    print("  Table size:", dataset["table_size"])
    print(
        "  Selected Program Outcome:",
        f"PO{program_outcome.code}",
        f"(id={program_outcome.id})",
    )
    print("  Matching mappings:", dataset["matching_count"])
    print(
        "Measurements:",
        f"{ROUNDS} rounds x {RUNS_PER_ROUND} executions after {WARMUP_RUNS} warm-up runs",
    )
    print()

    enabled = run_comparison(program_outcome.id, index_scans_enabled=True)
    disabled = run_comparison(program_outcome.id, index_scans_enabled=False)

    print_plan("=== Index scans enabled ===", enabled)
    print_plan("=== Index scans disabled ===", disabled)

    enabled_median = enabled["median_ms"]
    disabled_median = disabled["median_ms"]
    if disabled_median == 0:
        percentage_difference = 0.0
    else:
        percentage_difference = (
            (disabled_median - enabled_median) / disabled_median
        ) * 100

    print("=== COMPARISON ===")
    print(f"Index scans enabled median: {enabled_median:.4f} ms")
    print(f"Index scans disabled median: {disabled_median:.4f} ms")
    print(
        "Percentage difference "
        "(disabled vs enabled): "
        f"{percentage_difference:.2f}%"
    )
    print(
        "Scan with index scans enabled:",
        enabled["scan_type"],
        f"({INDEX_NAME} used)" if enabled["used_target_index"] else f"({INDEX_NAME} not used)",
    )
    print(
        "Scan with index scans disabled:",
        disabled["scan_type"],
        f"({INDEX_NAME} used)" if disabled["used_target_index"] else f"({INDEX_NAME} not used)",
    )

    if not enabled["used_target_index"]:
        print(
            "PostgreSQL did not use po_lo_lookup_idx when index scans were enabled."
        )

    if (
        not enabled["used_target_index"]
        or enabled_median >= disabled_median
        or abs(percentage_difference) < 5
    ):
        print(
            "The current dataset is too small to demonstrate a measurable "
            "improvement from po_lo_lookup_idx."
        )
    else:
        print(
            "Enabling index scans produced a measurable improvement "
            "on this dataset."
        )


if __name__ == "__main__":
    benchmark()
