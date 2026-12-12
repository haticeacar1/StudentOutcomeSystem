# Course PO Report Optimization

## Sprint 6 - Materialized View

### Objective

Improve the performance of course-level Program Outcome
(PO) achievement reports using a PostgreSQL materialized view.

### Implementation

- Created the `course_po_report_mv` materialized view.
- Precomputed weighted LO and PO achievement scores.
- Added a unique index on course and program outcome IDs.
- Integrated the materialized view into the course PO report.
- Implemented automatic refresh using Django signals.
- Used transaction.on_commit() to refresh after successful commits.
- Preserved the original calculation method for SQLite.

### Correctness Tests

The following scenarios were successfully tested:

- Single student PO calculation.
- Multiple students and learning outcomes.
- Weighted LO-to-PO mappings.
- Missing student grades.
- Automatic refresh after grade updates.
- SQLite compatibility.
- Comparison with the original calculation method.

The automated PostgreSQL test passed in 0.026 seconds.

### Benchmark Results

| Metric | Original Method | Materialized View |
|---|---:|---:|
| Average execution time | 2.5554 ms | 0.2089 ms |
| SQL queries | 11 | 2 |
| PO achievement score | 86.0 | 86.0 |

- Speedup: 12.24x
- Execution time reduction: 91.83%
- SQL query reduction: 81.82%

### Benchmark Methodology

The benchmark was performed locally using PostgreSQL,
with one enrolled student in the TEST321 course.

Each method was executed 100 times after a warm-up call.
Both methods returned identical results.

The benchmark measures report calculation and retrieval
time, excluding materialized view refresh costs.

### Running the Tests

```bash
DB_ENGINE=postgresql DB_USER="$(whoami)" python manage.py test students.test_materialized_view -v 2
```

### Running the Benchmark

```bash
DB_ENGINE=postgresql DB_USER="$(whoami)" python benchmark_materialized_view.py
```

### Limitations

- Materialized views are supported only on PostgreSQL.
- SQLite uses the original calculation method.
- Bulk operations and raw SQL changes do not automatically
  trigger Django save/delete signals.
- A manual refresh is required after such operations.
- Full refresh operations may increase write overhead
  and temporarily block report reads.
- PostgreSQL and Python rounding may differ in edge cases.
- Invalid cross-course assessment mappings are handled
  differently by the SQL and Python implementations.
- Performance on larger datasets has not yet been measured.

### Manual Refresh

```sql
REFRESH MATERIALIZED VIEW course_po_report_mv;
```

### Conclusion

The materialized view reduced report calculation time
and SQL query count while preserving the expected results
in the tested scenarios.