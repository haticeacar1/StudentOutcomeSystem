# Student Outcome System

Student Outcome System (SOS) is a Django web application for recording academic data and calculating Learning Outcome (LO) and Program Outcome (PO) achievement. It supports course and enrollment management, assessment and grade entry, weighted outcome mapping, role-based access, bilingual pages, CSV and PDF imports, and outcome reports.

This repository is the **CSE 311 Software Engineering / CSE 321 Data Systems** team project for team **girlpower** at Acıbadem University.

## Table of Contents

1. [Project Overview and Objectives](#1-project-overview-and-objectives)
2. [Team Information](#2-team-information)
3. [Complete Feature Overview](#3-complete-feature-overview)
4. [Technology Stack](#4-technology-stack)
5. [System Architecture](#5-system-architecture)
6. [Database Design and Entity Relationships](#6-database-design-and-entity-relationships)
7. [Installation and Setup Instructions](#7-installation-and-setup-instructions)
8. [PostgreSQL Configuration](#8-postgresql-configuration)
9. [Environment Variables and Security](#9-environment-variables-and-security)
10. [Authentication, User Roles, Permissions, and Data Isolation](#10-authentication-user-roles-permissions-and-data-isolation)
11. [Django Admin and User Management](#11-django-admin-and-user-management)
12. [Assessment–LO–PO Calculation Methodology](#12-assessmentlopo-calculation-methodology)
13. [Combined Student PO Profile](#13-combined-student-po-profile)
14. [Student Dashboard with Combined PO Performance Chart](#14-student-dashboard-with-combined-po-performance-chart)
15. [Department Performance Dashboard and Course Comparisons](#15-department-performance-dashboard-and-course-comparisons)
16. [CSV Bulk Grade Import and Transaction Rollback](#16-csv-bulk-grade-import-and-transaction-rollback)
17. [PDF Program Outcome Import](#17-pdf-program-outcome-import)
18. [Turkish and English Language Support](#18-turkish-and-english-language-support)
19. [PostgreSQL Materialized Views and Refresh Mechanisms](#19-postgresql-materialized-views-and-refresh-mechanisms)
20. [Database Indexes and Performance Benchmarks](#20-database-indexes-and-performance-benchmarks)
21. [Transactions and Isolation](#21-transactions-and-isolation)
22. [Automated Testing](#22-automated-testing)
23. [GitHub Actions CI/CD](#23-github-actions-cicd)
24. [Project Structure](#24-project-structure)
25. [Known Limitations and Future Improvements](#25-known-limitations-and-future-improvements)

## 1. Project Overview and Objectives

SOS stores students, courses, enrollments, assessments, grades, learning outcomes, and program outcomes in a relational database. Assessment–LO and LO–PO mappings carry numeric weights so that recorded grades can be converted into LO and PO achievement scores.

The main objectives are:

- Keep academic records in a structured relational schema with uniqueness and range constraints.
- Calculate LO scores, course-level PO scores, combined student PO scores, and department-wide PO averages from measured grades and mapping weights.
- Present those results on student, course, combined-profile, and department dashboards.
- Restrict pages and records by role.
- Provide English and Turkish interfaces.
- Use PostgreSQL for normal operation, with SQLite as a fallback when PostgreSQL is not configured.

## 2. Team Information

| Item | Details |
| --- | --- |
| Team | girlpower |
| Members | Nehir Nur Hutoğlu |
|  | Nehir Çinik |
|  | Berfin Güneri |
|  | Hatice Sudenaz Acar |
| Institution | Acıbadem University |
| Courses | CSE311 Software Engineering and CSE321 Data Systems |

## 3. Complete Feature Overview

- Session-based login and logout. Unauthenticated users are redirected to the login page.
- Role-based authorization for Admin, Instructor, Student, Department Head, and Viewer.
- Create, list, edit, and delete workflows for students, courses, enrollments, outcomes, mappings, assessments, and grades, according to role.
- Role-scoped dashboard counts.
- Student dashboard chart of the signed-in student's combined PO scores.
- Student performance results for a selected enrollment, including LO scores, PO scores, and progress bars.
- Course PO achievement report with contributing student counts and average scores.
- Combined Student Program Outcome Profile across all enrolled courses.
- Department Performance Dashboard with department-wide PO averages, highest and lowest outcomes, a bar chart, and course-level comparison.
- CSV grade import for one assessment, with full-file rollback when any row is invalid.
- PDF program outcome import for Admin and Department Head accounts.
- Assessment weight validation so a course total cannot exceed 100%.
- Transactional grade editing that keeps the previous score if validation fails.
- English and Turkish language switcher.
- PostgreSQL index `po_lo_lookup_idx` and materialized view `course_po_report_mv`.
- Automated tests and GitHub Actions workflows.
- Optional `generate_data` management command for sample academic records.

## 4. Technology Stack

| Layer | Technology |
| --- | --- |
| Language | Python 3.13 recommended, matching CI |
| Web framework | Django 6.1.2 |
| Database | PostgreSQL, with SQLite fallback |
| PostgreSQL driver | `psycopg[binary]` 3.3.10 |
| Environment loading | `python-dotenv` 1.2.4 |
| PDF text extraction | `pypdf` 6.21.4 |
| Frontend | Django templates, HTML, CSS, and a small amount of JavaScript |
| Charts | CSS progress bars driven by calculated scores |
| Authentication | Django users, groups, sessions, and login-required middleware |
| Localization | Django i18n with `locale/tr/LC_MESSAGES/django.po` and `django.mo` |
| CI/CD | GitHub Actions |

Exact package versions are listed in `requirements.txt`. GitHub Actions uses Python 3.13, which is the recommended local version.

## 5. System Architecture

The project is a single Django application:

- `config/` contains settings, URL routing, and WSGI/ASGI entry points.
- `students/` contains models, forms, views, permissions, calculation services, CSV import, PDF import, templates, signals, and tests.
- `students/services.py` calculates LO scores, course PO scores, combined student PO scores, and department performance aggregates.
- `students/permissions.py` checks Django groups and raises `PermissionDenied` for unauthorized views.
- `students/csv_import.py` validates and saves bulk grades.
- `students/pdf_import.py` extracts program outcomes from text-based PDF files.
- `students/signals.py` refreshes the PostgreSQL materialized view after relevant model changes.
- `locale/` stores Turkish translations.
- Templates extend `students/templates/students/base.html`, which provides the sidebar, language switcher, and shared layout.

Request flow:

1. Login-required middleware sends anonymous users to `/login/`.
2. The view checks the user's role.
3. Querysets are filtered for Student and Instructor accounts where the view implements data isolation.
4. Outcome pages call the calculation services. On PostgreSQL, the course PO report and the department course comparison read `course_po_report_mv`.

## 6. Database Design and Entity Relationships

| Model | Purpose |
| --- | --- |
| `Student` | Student number, name, email, and optional linked user account |
| `Course` | Course code, name, semester, and assigned instructors |
| `ProgramOutcome` | Program-level outcome code and description |
| `LearningOutcome` | Course-specific outcome; unique per course and code |
| `LearningOutcomeProgramOutcome` | Weighted LO–PO mapping; weight is an integer from 1 to 5 |
| `Enrollment` | Unique student–course registration |
| `Assessment` | Named course assessment with a percentage weight |
| `Grade` | Unique score for one enrollment and assessment, from 0 to 100 |
| `AssessmentLearningOutcome` | Weighted assessment–LO mapping; weight is from 0 to 1 |

Relationships:

- A student may be linked to at most one Django user, and a user may be linked to at most one student.
- A course may have many instructors through `Course.instructors`.
- A student enrolls in a course through `Enrollment`.
- A course has many assessments, learning outcomes, and enrollments.
- A grade belongs to one enrollment and one assessment of the same course.
- An assessment maps to learning outcomes of the same course.
- A learning outcome maps to program outcomes.

Important constraints:

- One enrollment per student and course.
- One grade per enrollment and assessment.
- One Assessment–LO mapping per assessment and learning outcome.
- One LO–PO mapping per learning outcome and program outcome.
- Unique student number, student email, course code, program outcome code, and course learning-outcome code.

Admin can link a student record to a user account from the student form. Instructor assignment is stored on `Course.instructors` and is managed in Django admin. The course form in the application does not edit instructor assignments.

## 7. Installation and Setup Instructions

Python 3.13 is recommended so the local environment matches GitHub Actions CI.

### 1. Clone the repository

```bash
git clone https://github.com/haticeacar1/StudentOutcomeSystem.git
cd StudentOutcomeSystem
```

### 2. Create a virtual environment and install dependencies

```bash
python3.13 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
```

On Windows, activate the environment with `venv\Scripts\activate`. If `python3.13` is not on `PATH`, use the local Python 3.13 executable.

### 3. Create a `.env` file

Django loads environment variables from a `.env` file in the project root. `DJANGO_SECRET_KEY` is required.

```env
DJANGO_SECRET_KEY=replace-with-a-secret-key
DJANGO_DEBUG=True
DJANGO_ALLOWED_HOSTS=localhost,127.0.0.1,[::1]
```

Do not commit `.env`. It is listed in `.gitignore`.

### 4. Configure the database

For PostgreSQL, follow [Section 8](#8-postgresql-configuration) and [POSTGRESQL_SETUP.md](POSTGRESQL_SETUP.md). If `DB_ENGINE` is not set to `postgresql`, the application uses SQLite at `db.sqlite3`.

### 5. Apply migrations

```bash
python manage.py migrate
```

Migrations create the academic tables, role groups, the LO–PO lookup index, and, on PostgreSQL, the `course_po_report_mv` materialized view.

### 6. Create an administrator account

```bash
python manage.py createsuperuser
```

A superuser is treated as Admin by the permission helpers. Other users can be created in Django admin at `/admin/` and assigned to one of the role groups: `Admin`, `Instructor`, `Student`, `Department Head`, or `Viewer`.

To let a Student account see its own records, link that user on the corresponding student record.

To let an Instructor see assigned-course data, add the instructor user to the course in Django admin.

### 7. Start the development server

```bash
python manage.py runserver
```

Open `http://127.0.0.1:8000/` and sign in.

### Optional sample data

```bash
python manage.py generate_data
```

| Argument | Default |
| --- | --- |
| `--students` | 100 |
| `--courses` | 10 |
| `--program-outcomes` | 5 |
| `--learning-outcomes-per-course` | 3 |
| `--enrollments-per-student` | 3 |

The command creates or reuses records with identifiers such as `TEST000001` and `TST001`. It adds enrollments, Midterm/Project/Final assessments, Assessment–LO mappings, LO–PO mappings, and grades. It does not create user accounts or delete existing records. Run it only against a database where extra sample records are acceptable.

## 8. PostgreSQL Configuration

PostgreSQL is selected only when `DB_ENGINE=postgresql`. Create a database, then set the connection variables.

```bash
createdb student_outcome_db
```

Example local configuration:

```env
DB_ENGINE=postgresql
DB_NAME=student_outcome_db
DB_USER=your_postgresql_username
DB_PASSWORD=your_postgresql_password_or_leave_empty
DB_HOST=localhost
DB_PORT=5432
```

Then apply migrations and start the server with the same environment. The connection uses `READ COMMITTED` isolation.

`DB_PASSWORD` may be empty when the local PostgreSQL authentication method does not require a password, for example peer or trust authentication. If the local server requires password authentication, set `DB_PASSWORD` to that account's password.

If `DB_ENGINE` is unset or set to any other value, Django uses SQLite. SQLite supports the application features that do not depend on PostgreSQL-only objects. The course PO report and the department course comparison then calculate averages in Python. Materialized-view tests are skipped unless the active database is PostgreSQL.

See [POSTGRESQL_SETUP.md](POSTGRESQL_SETUP.md) for the PostgreSQL setup notes used by this project.

## 9. Environment Variables and Security

| Variable | Required | Purpose |
| --- | --- | --- |
| `DJANGO_SECRET_KEY` | Yes | Django secret key |
| `DJANGO_DEBUG` | No | Enables debug mode when set to `1`, `true`, `yes`, or `on`. Default is off. |
| `DJANGO_ALLOWED_HOSTS` | No | Comma-separated host list. Default is `localhost,127.0.0.1,[::1]`. |
| `DB_ENGINE` | No | Set to `postgresql` to use PostgreSQL |
| `DB_NAME` | No | PostgreSQL database name; default `student_outcome_db` |
| `DB_USER` | When using PostgreSQL | PostgreSQL username |
| `DB_PASSWORD` | No | PostgreSQL password. May be empty when local PostgreSQL authentication does not require a password. Default is an empty string. |
| `DB_HOST` | No | PostgreSQL host; default `localhost` |
| `DB_PORT` | No | PostgreSQL port; default `5432` |

Security notes:

- Keep `DJANGO_SECRET_KEY` and database credentials out of source control.
- Use placeholder values in documentation and local examples.
- `.env` and `.env.*` are ignored by Git.
- `DEBUG` defaults to off unless `DJANGO_DEBUG` is explicitly enabled.
- Passwords are stored with Django's authentication system. This README does not document any account passwords.

## 10. Authentication, User Roles, Permissions, and Data Isolation

Authentication uses Django sessions. Login is at `/login/` and logout is at `/logout/`. After login, users are sent to the dashboard.

Roles are Django groups created by migrations. Authorization is enforced in views, not only in the interface. A superuser is treated as Admin.

| Role | Access summary |
| --- | --- |
| Admin | Full academic management, including students, courses, enrollments, grades, mappings, PDF import, and reports. |
| Department Head | Department-wide viewing and reports. Can manage program outcomes, PDF import, LO–PO mappings, and assessments. Cannot create or delete students, courses, or enrollments. |
| Instructor | Assigned-course learning outcomes, grades, Assessment–LO mappings, CSV import, enrollments, and reports. Can create and edit learning outcomes and grades for assigned courses. Cannot manage assessments, students, courses, enrollments, program outcomes, or PDF import. |
| Student | Own student record, enrolled courses, own enrollments, own grades, performance results, course PO reports, own combined PO profile, and own dashboard PO chart. |
| Viewer | Read-only access to shared academic lists and reports. Cannot create or edit records, and cannot open the combined PO profile or the department dashboard. |

Additional isolation rules:

- Students see only their own student, enrollment, grade, course, and performance data.
- Instructors who are not Admin or Department Head see assigned-course grades, assessments, learning outcomes, and course PO reports. Enrollment lists for instructors who are not Admin are limited to assigned courses.
- Combined PO Profile is available to Student, Department Head, and Admin. Instructors and Viewers receive HTTP 403. A student who requests another student's profile through the URL or `student` query parameter also receives HTTP 403.
- Department Head and Admin can open any student's combined profile and use the student selector.
- Department Performance Dashboard is available only to Admin and Department Head.
- PDF program outcome upload is available only to Admin and Department Head. A Student request receives HTTP 403.

## 11. Django Admin and User Management

The application uses Django's built-in Admin Panel at `/admin/`. There is no custom user-management interface in the SOS pages.

Django Admin access requires an active staff account: the user must have both `is_active` and `is_staff` set. A superuser account meets this requirement. After login, Django model-level permissions determine which add, change, delete, and view operations are available. Superusers receive all model permissions. Other staff users receive only the permissions assigned to their account or groups.

Django admin is used to:

- Create and edit user accounts.
- Assign users to role groups.
- Set the active, staff, and superuser flags that control Admin Panel access.
- Assign instructors to courses.
- Inspect or edit registered academic models.

The SOS student form can link an existing user to a student record. SOS role groups control application pages. Those application roles are separate from Django Admin staff status and model-level permissions.

## 12. Assessment–LO–PO Calculation Methodology

Scores are calculated in `students/services.py`. Missing grades are left out of both the numerator and the denominator. A recorded score of `0` is kept. If no measured contribution remains, the function returns `None`. Results are rounded to two decimal places.

`Assessment.weight` is the course assessment percentage shown on the assessment list. LO calculation uses the Assessment–LO mapping weight, not that percentage.

### Learning Outcome score

For one enrollment and one learning outcome:

```text
LO score = Σ (grade × Assessment–LO weight) / Σ (Assessment–LO weights of graded assessments)
```

Example from the calculation tests: midterm `90` with weight `0.6` and project `80` with weight `0.4`:

```text
LO score = (90 × 0.6 + 80 × 0.4) / (0.6 + 0.4) = 86.00
```

### Course Program Outcome score

For one enrollment and one program outcome:

```text
PO score = Σ (LO score × LO–PO weight) / Σ (LO–PO weights of measured learning outcomes)
```

Only learning outcomes from the enrollment's course are included. In the calculation tests, a single LO score of `86.00` mapped to a program outcome produces a course PO score of `86.00`.

If two measured learning outcomes contribute to the same program outcome, for example LO scores `80` and `90` with weights `2` and `3`:

```text
PO score = (80 × 2 + 90 × 3) / (2 + 3) = 86.00
```

### Course PO report

For a selected course, the report lists mapped program outcomes, the number of students with a PO score, and the average of those scores. Students without a measured PO score are excluded from the average.

On PostgreSQL, the report reads precomputed rows from `course_po_report_mv`. On SQLite, it calculates the same averages in Python with `calculate_po_score()`.

## 13. Combined Student PO Profile

The Combined Student Program Outcome Profile shows every configured Program Outcome for one student across all enrolled courses. The page is available at `/students/combined-po-profile/`.

The combined score is the weighted average of all measured LO scores mapped to that program outcome:

```text
Combined PO score = Σ (LO score × LO–PO weight) / Σ (LO–PO weights of measured learning outcomes)
```

The calculation:

- includes measured scores from every enrolled course;
- excludes missing LO scores from the numerator and denominator;
- preserves a valid score of zero;
- returns no score when the student has no enrollments or the outcome has no measured contribution.

Example: a student has LO score `80` with LO–PO weight `2` in one course and LO score `90` with LO–PO weight `3` in another course, both mapped to the same program outcome:

```text
Combined PO score = (80 × 2 + 90 × 3) / (2 + 3) = 86.00
```

The page shows the combined score, the number of contributing courses, and a progress bar. An unmeasured outcome is labeled separately from a measured score of zero.

Students see only their own profile. Department Head and Admin can select any student.

## 14. Student Dashboard with Combined PO Performance Chart

Users with the Student role see a dashboard chart titled **My Program Outcome Performance**. The chart uses `get_combined_po_profile()` and shows the signed-in student's combined PO scores across enrolled courses.

Chart behavior:

- All configured program outcomes are listed, including unmeasured outcomes.
- Measured scores use horizontal bars on a 0–100 scale.
- Unmeasured outcomes are shown as `N/A` with an empty bar, not as zero.
- A valid score of zero is preserved.
- A linked student can open the Combined PO Profile from the dashboard.

Other roles keep the original recorded-activity chart of database counts. Dashboard totals remain scoped to the signed-in role: department-wide for Admin, Department Head, and Viewer; assigned-course totals for Instructor; own records for Student.

## 15. Department Performance Dashboard and Course Comparisons

The Department Performance Dashboard is available at `/students/department-performance/` to Admin and Department Head accounts.

The page shows:

- Total students, courses, and program outcomes.
- Number of students with at least one measured combined PO score.
- Overall department PO achievement average.
- Department-wide average and contributing-student count for each program outcome.
- A bar chart of department-wide PO achievement.
- Highest and lowest measured program outcomes.
- A course-level comparison table with enrollment counts, measured PO counts, course PO averages, and links to the course PO report.

Aggregation rules:

- Each student's combined PO score is calculated with the same rules as the combined profile.
- A department-wide PO average is the equal-weighted mean of students' measured combined PO scores.
- Missing scores are omitted. Valid zero scores are included.
- The overall department average is the equal-weighted mean of the measured department-wide PO averages.
- Course comparison uses the existing course PO report averages. On PostgreSQL those averages come from `course_po_report_mv`. On SQLite they are calculated in Python.

## 16. CSV Bulk Grade Import and Transaction Rollback

Admin and Instructor accounts can upload grades at `/students/grades/upload/`. Instructors can select assessments only from assigned courses.

The CSV file must:

- be a `.csv` file encoded as UTF-8;
- contain a header row with `student_number` and `score`;
- use a comma or semicolon delimiter.

The importer also accepts a comma as the decimal separator in the score field. Each student number must belong to a student enrolled in the selected assessment's course. Scores must be between 0 and 100, and a student number cannot appear twice.

If any row is invalid, no grades from that file are saved. If every row is valid, grades are created or updated in one database transaction. Uploading the same valid file again updates existing grades for that assessment. `sample_grades.csv` shows the expected columns.

## 17. PDF Program Outcome Import

Admin and Department Head accounts can upload program outcomes at `/students/program-outcomes/upload/`. Students, Instructors, and Viewers cannot open this page.

The importer uses `pypdf` to extract text. The PDF must contain extractable text in the supported format. Scanned image-only PDFs are not supported, and the importer does not perform OCR.

Supported entry formats include lines that begin with `PO` or `PÇ`, followed by a numeric code. Optional separators include `:`, `.`, `)`, and `-`. Examples:

```text
PO1: Apply engineering knowledge.
PO2: Analyze and solve engineering problems.
PÇ1. Apply engineering knowledge.
```

Import rules:

- Only `.pdf` files are accepted.
- The file must be no larger than 5 MB.
- The file must contain at most 30 pages.
- Password-protected PDFs are rejected.
- Outcome codes must be between 1 and 32767.
- Each outcome must have a description.
- A duplicate code inside the same PDF is rejected.
- If a code already exists with the same description after whitespace normalization, the row is skipped.
- If a code already exists with a different description, the import fails.
- All creates run in one atomic transaction. A validation error rolls back outcomes created from that file.

On success, the page reports how many outcomes were added and how many already existed.

Automated tests cover successful import, duplicate skipping, missing descriptions with rollback, Department Head access, and Student denial. PDF import was also manually verified for successful creation, duplicate handling, conflicting descriptions, rollback, and student access restrictions.

## 18. Turkish and English Language Support

English is the default language. Users can switch to Turkish with the EN / TR control on the login page and in the top bar.

- The selected language is stored in a cookie, so it remains after login and logout.
- The browser `Accept-Language` header is ignored.
- Interface text, form labels, validation messages, CSV import errors, and PDF import messages are translated.
- User-entered records such as course names and outcome descriptions are displayed as stored.

If translation files are edited, compile them with:

```bash
python manage.py compilemessages
```

## 19. PostgreSQL Materialized Views and Refresh Mechanisms

On PostgreSQL, migration `0005_course_po_materialized_view` creates `course_po_report_mv` and a unique index on `(course_id, program_outcome_id)`. The view stores, for each course and program outcome, the number of students with a score and the average PO score.

The view computes weighted LO scores from grades and Assessment–LO weights, then weighted course PO scores from LO–PO weights.

Refresh behavior:

- Django `post_save` and `post_delete` signals refresh the view after commits that change students, courses, enrollments, grades, assessments, outcomes, or mappings.
- Refresh is scheduled with `transaction.on_commit()`, so it runs only after a successful commit.
- SQLite skips view creation and uses the Python report path.
- Bulk operations and raw SQL changes do not trigger Django model signals. After those operations, refresh the view manually:

```sql
REFRESH MATERIALIZED VIEW course_po_report_mv;
```

See [MATERIALIZED_VIEW.md](MATERIALIZED_VIEW.md) for the view design, refresh behavior, and documented local benchmark notes.

## 20. Database Indexes and Performance Benchmarks

### Indexes

| Index | Object | Columns |
| --- | --- | --- |
| `po_lo_lookup_idx` | `LearningOutcomeProgramOutcome` | `(program_outcome, learning_outcome)` |
| `course_po_report_mv_idx` | `course_po_report_mv` | unique `(course_id, program_outcome_id)` |

The models also define unique constraints for course learning outcomes, enrollments, grades, and mappings.

### Materialized view benchmark

The results below were measured locally against PostgreSQL database `student_outcome_db` with `benchmark_materialized_view.py --course CSE311`. The script accepts `CSE311` and resolves it to the stored course code `CSE 311`.

```bash
DB_ENGINE=postgresql DB_NAME=student_outcome_db DB_USER=your_postgresql_username python benchmark_materialized_view.py --course CSE311
```

Dataset and measurement conditions:

- Active database: PostgreSQL `student_outcome_db`
- Course: CSE 311, Software Engineering
- Enrolled students: 20
- Mapped program outcomes in the report: 7 (`PO1`, `PO2`, `PO3`, `PO4`, `PO6`, `PO7`, `PO10`)
- Each method was executed 100 times after one warm-up call
- Materialized-view refresh cost was excluded

| Metric | Original Python method | Materialized view |
| --- | ---: | ---: |
| Average execution time | 249.9984 ms | 0.2056 ms |
| SQL queries | 1402 | 2 |
| Speedup | — | 1216.10x |
| Time reduction | — | 99.92% |

Result consistency: the Python calculation and the materialized view returned identical rows for CSE 311. No rounding differences were observed in this run.

```text
Old result: [(3, 20, 74.01), (4, 20, 70.34), (5, 20, 68.72), (6, 20, 74.01), (8, 20, 74.2), (9, 20, 74.2), (12, 20, 66.7)]
New result: [(3, 20, 74.01), (4, 20, 70.34), (5, 20, 68.72), (6, 20, 74.01), (8, 20, 74.2), (9, 20, 74.2), (12, 20, 66.7)]
```

Each tuple is `(program_outcome_id, student_count, average_score)`.

Limitations of this measurement:

- The figures describe one local run on the current 20-student CSE 311 dataset.
- The Python method issues many per-enrollment queries, so its query count grows with enrollment and mapping volume.
- Refresh time is not included.
- [MATERIALIZED_VIEW.md](MATERIALIZED_VIEW.md) still records an earlier historical benchmark on a one-student `TEST321` course. Those older figures are not the current measured results.

### PostgreSQL index benchmark

`benchmark_postgresql_indexes.py` is a read-only comparison of `po_lo_lookup_idx`. It uses transaction-local planner settings, `EXPLAIN (ANALYZE, BUFFERS)`, and median execution times. It does not drop indexes or change records. The script takes no command-line arguments.

```bash
DB_ENGINE=postgresql DB_NAME=student_outcome_db DB_USER=your_postgresql_username python benchmark_postgresql_indexes.py
```

Measured dataset:

- Database: PostgreSQL `student_outcome_db`
- Index: `po_lo_lookup_idx`
- LO–PO mappings: 32
- Table size: 8192 bytes
- Selected program outcome: PO2 (`id=4`)
- Matching mappings: 6
- Measurements: 5 rounds × 200 executions after 20 warm-up runs

| Planner mode | Scan type | `po_lo_lookup_idx` used | Median execution time |
| --- | --- | --- | ---: |
| Index scans enabled | Seq Scan | No | 0.0490 ms |
| Index scans disabled | Seq Scan | No | 0.0482 ms |

Percentage difference, disabled versus enabled: `-1.55%`.

Query plan with index scans enabled:

```text
Sort  (cost=1.02..1.03 rows=1 width=10) (actual time=0.009..0.010 rows=6 loops=1)
  Sort Key: learning_outcome_id
  Sort Method: quicksort  Memory: 25kB
  Buffers: shared hit=4
  ->  Seq Scan on students_learningoutcomeprogramoutcome  (cost=0.00..1.01 rows=1 width=10) (actual time=0.002..0.003 rows=6 loops=1)
        Filter: (program_outcome_id = 4)
        Rows Removed by Filter: 26
        Buffers: shared hit=1
Planning:
  Buffers: shared hit=5
Planning Time: 0.017 ms
Execution Time: 0.013 ms
```

Query plan with index scans disabled:

```text
Sort  (cost=1.02..1.03 rows=1 width=10) (actual time=0.003..0.004 rows=6 loops=1)
  Sort Key: learning_outcome_id
  Sort Method: quicksort  Memory: 25kB
  Buffers: shared hit=1
  ->  Seq Scan on students_learningoutcomeprogramoutcome  (cost=0.00..1.01 rows=1 width=10) (actual time=0.001..0.003 rows=6 loops=1)
        Filter: (program_outcome_id = 4)
        Rows Removed by Filter: 26
        Buffers: shared hit=1
Planning Time: 0.012 ms
Execution Time: 0.006 ms
```

Round medians with index scans enabled: `0.0489, 0.0490, 0.0496, 0.0489, 0.0491` ms.
Round medians with index scans disabled: `0.0482, 0.0482, 0.0484, 0.0479, 0.0485` ms.

PostgreSQL did not use `po_lo_lookup_idx` when index scans were enabled. The current 32-row mapping table is too small to demonstrate a measurable improvement from the index. Planner settings were applied with `SET LOCAL` inside a transaction and were not changed permanently.

`benchmark_indexes.py` is a separate SQLite script that forces indexed and unindexed lookups. It is not part of the automated test suite.

## 21. Transactions and Isolation

- PostgreSQL connections use `READ COMMITTED` isolation.
- CSV grade import saves all valid rows in `transaction.atomic()`. Invalid files save nothing.
- PDF program outcome import creates outcomes in `transaction.atomic()`. Validation errors roll back the file's changes.
- Grade editing uses `transaction.atomic()` and `select_for_update()`. If validation fails, the previous score remains.
- Materialized-view refresh is registered with `transaction.on_commit()`, so a rolled-back write does not refresh the view.
- `generate_data` runs inside a single atomic transaction.

The project does not implement table partitioning, replication, or additional fault-tolerance mechanisms.

## 22. Automated Testing

Run the full suite with:

```bash
python manage.py test
```

To run the suite against PostgreSQL:

```bash
DB_ENGINE=postgresql DB_NAME=student_outcome_db DB_USER=your_postgresql_username python manage.py test
```

Django creates a separate test database. The PostgreSQL materialized-view tests run only when the test database is PostgreSQL.

The latest locally verified PostgreSQL test run passed all 110 tests in 15.728 seconds.

The suite covers:

- authentication and role existence;
- role-based access and data isolation;
- LO and PO calculation;
- combined PO calculation, missing grades, zero scores, and combined-profile permissions;
- student dashboard PO chart behavior;
- department dashboard aggregation, permissions, and course comparison;
- CSV import success and rejection cases;
- PDF import creation, duplicate handling, missing descriptions, and access control;
- transactional grade editing;
- English and Turkish page rendering;
- PostgreSQL materialized-view report results.

## 23. GitHub Actions CI/CD

### Continuous integration

`.github/workflows/ci.yml` runs on pushes and pull requests targeting `main`.

The job:

1. Starts a PostgreSQL 17 service with database `student_outcome_db`.
2. Checks out the repository.
3. Sets up Python 3.13.
4. Installs `requirements.txt`.
5. Runs `python manage.py test` with `DJANGO_SECRET_KEY` from GitHub secrets and PostgreSQL connection variables, including `DB_ENGINE=postgresql`.

CI therefore tests against PostgreSQL, including materialized-view behavior.

### Continuous delivery

`.github/workflows/cd.yml` runs on pushes to `main` and can also be started manually.

The job:

1. Checks out the repository.
2. Sets up Python 3.13.
3. Installs dependencies.
4. Runs `python manage.py test`. The CD workflow does not start PostgreSQL and does not set `DB_ENGINE=postgresql`, so those tests use the SQLite fallback.
5. Creates `deployment/student-outcome-system.zip` with `git archive`.
6. Uploads that zip as the `student-outcome-system` artifact, retained for 7 days.

The workflow packages the repository. It does not deploy the application to a live production server.

## 24. Project Structure

```text
StudentOutcomeSystem/
├── .github/workflows/
│   ├── ci.yml
│   └── cd.yml
├── config/
│   ├── settings.py
│   ├── urls.py
│   ├── wsgi.py
│   └── asgi.py
├── locale/tr/LC_MESSAGES/
│   ├── django.po
│   └── django.mo
├── students/
│   ├── management/commands/generate_data.py
│   ├── migrations/
│   ├── static/students/app.css
│   ├── templates/
│   ├── admin.py
│   ├── csv_import.py
│   ├── forms.py
│   ├── models.py
│   ├── pdf_import.py
│   ├── permissions.py
│   ├── services.py
│   ├── signals.py
│   ├── urls.py
│   ├── views.py
│   └── test_*.py
├── benchmark_indexes.py
├── benchmark_materialized_view.py
├── benchmark_postgresql_indexes.py
├── MATERIALIZED_VIEW.md
├── POSTGRESQL_SETUP.md
├── manage.py
├── requirements.txt
└── sample_grades.csv
```

`db.sqlite3`, `.env`, and the local virtual environment are local files and are not required to be committed.

## 25. Known Limitations and Future Improvements

Known limitations:

- SQLite does not create or refresh `course_po_report_mv`. Course reports and department course comparison then use Python calculations.
- Materialized-view refresh happens after Django model save and delete signals. Raw SQL and some bulk operations need a manual refresh.
- Full materialized-view refresh can add write overhead and temporarily block report reads.
- PostgreSQL and Python rounding may differ by 0.01 in edge cases.
- Invalid cross-course assessment mappings are handled differently by the SQL view and the Python services.
- PDF import requires extractable text in the supported `PO` / `PÇ` format. OCR is not implemented.
- Instructor assignment is managed in Django admin, not on the course form.
- User accounts and role groups are managed in Django admin. SOS has no custom user-management pages.
- CD packages an artifact and does not deploy to a production server.
- The current PostgreSQL index benchmark used 32 LO–PO mappings, and PostgreSQL did not use `po_lo_lookup_idx` on that dataset.
- The current materialized-view benchmark measured CSE 311 with 20 enrolled students. Results can differ on other courses or larger datasets.
- `MATERIALIZED_VIEW.md` still contains an earlier historical one-student benchmark and is not the current measured result set.
- Partitioning, replication, and fault-tolerance mechanisms are not implemented.

Possible future improvements, none of which are currently implemented:

- Measure index and materialized-view performance on a larger dataset.
- Refresh the materialized view after bulk imports that bypass model signals, or document an operational refresh step for those paths.
- Align CD tests with the PostgreSQL configuration used by CI.
- Add OCR only if scanned PDF import becomes a requirement.
