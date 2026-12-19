# Student Outcome System

Student Outcome System (SOS) is a Django web application for recording academic data and calculating Learning Outcome (LO) and Program Outcome (PO) achievement. It supports course management, assessment and grade entry, weighted outcome mapping, role-based access, bilingual pages, and outcome reports.

This repository is the **CSE 311 / CSE 321 Team Project** for team **girlpower**.

## Team

| Name |
| --- |
| Nehir Nur Hutoğlu |
| Nehir Çinik |
| Berfin Güneri |
| Hatice Sudenaz Acar |

## Objectives

- Store students, courses, enrollments, assessments, and grades in a relational database.
- Define Learning Outcomes, Program Outcomes, and weighted Assessment–LO and LO–PO mappings.
- Calculate LO and PO scores from measured grades and mapping weights.
- Show course-level PO achievement and a combined student PO profile across enrolled courses.
- Restrict pages and records by user role.
- Provide English and Turkish interfaces.
- Support PostgreSQL in normal use, with SQLite as a fallback when PostgreSQL is not configured.

## Main Features

- Login, logout, and session-based authentication. Unauthenticated users are redirected to the login page.
- Role-based authorization for Admin, Instructor, Student, Department Head, and Viewer.
- Create, list, edit, and delete workflows for students, courses, enrollments, outcomes, mappings, assessments, and grades, according to role.
- Dashboard counts scoped to the signed-in role.
- Student performance results for a selected enrollment, including LO scores, PO scores, and progress bars.
- Course PO achievement report with student counts and average scores.
- Combined Student Program Outcome Profile across all enrolled courses.
- CSV grade import for one assessment.
- Assessment weight validation so a course total cannot exceed 100%.
- Transactional grade editing that keeps the previous score if validation fails.
- English and Turkish language switcher.
- PostgreSQL indexes and a materialized view for course PO reports.
- Automated tests and GitHub Actions workflows.

## Technology Stack

| Layer | Technology |
| --- | --- |
| Language | Python |
| Web framework | Django 6.1.2 |
| Database | PostgreSQL, with SQLite fallback |
| PostgreSQL driver | `psycopg[binary]` 3.3.10 |
| Environment loading | `python-dotenv` 1.2.4 |
| Frontend | Django templates, HTML, CSS, and a small amount of JavaScript |
| Authentication | Django users, groups, sessions, and login-required middleware |
| Localization | Django i18n with `locale/tr/LC_MESSAGES/django.po` and `django.mo` |
| CI/CD | GitHub Actions |

Exact package versions are listed in `requirements.txt`.

## System Architecture

The project is a single Django application:

- `config/` contains settings, URL routing, and WSGI/ASGI entry points.
- `students/` contains models, forms, views, permissions, calculation services, CSV import, templates, and tests.
- `students/services.py` calculates LO scores, course PO scores, and combined student PO scores.
- `students/permissions.py` checks Django groups and raises `PermissionDenied` for unauthorized views.
- `students/signals.py` refreshes the PostgreSQL materialized view after relevant model changes.
- `locale/` stores Turkish translations.
- Templates extend `students/templates/students/base.html`, which provides the sidebar, language switcher, and shared layout.

Request flow:

1. Login-required middleware sends anonymous users to `/login/`.
2. The view checks the user's role.
3. Querysets are filtered for Student and Instructor accounts where the view implements data isolation.
4. Outcome pages call the calculation services, or the PostgreSQL materialized view for the course PO report.

## Database Overview

The application uses Django models for these records:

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

Important constraints:

- One enrollment per student and course.
- One grade per enrollment and assessment.
- One Assessment–LO mapping per assessment and learning outcome.
- One LO–PO mapping per learning outcome and program outcome.

Admin can link a student record to a user account from the student form. Instructor assignment is stored on `Course.instructors` and can be managed in Django admin.

## Installation and Local Setup

### 1. Create a virtual environment and install dependencies

```bash
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
```

On Windows, activate the environment with `venv\Scripts\activate`.

### 2. Create a `.env` file

Django loads environment variables from a `.env` file in the project root. `DJANGO_SECRET_KEY` is required.

```env
DJANGO_SECRET_KEY=replace-with-a-secret-key
```

Do not commit `.env`. It is listed in `.gitignore`.

### 3. Configure the database

For PostgreSQL, follow [POSTGRESQL_SETUP.md](POSTGRESQL_SETUP.md) and add the database variables shown below. If `DB_ENGINE` is not set to `postgresql`, the application uses SQLite at `db.sqlite3`.

### 4. Apply migrations

```bash
python manage.py migrate
```

Migrations create the academic tables, role groups, the LO–PO lookup index, and, on PostgreSQL, the `course_po_report_mv` materialized view.

### 5. Create an administrator account

```bash
python manage.py createsuperuser
```

A superuser is treated as Admin by the permission helpers. Other users can be created in Django admin at `/admin/` and assigned to one of the role groups: `Admin`, `Instructor`, `Student`, `Department Head`, or `Viewer`.

To let a Student account see its own records, link that user on the corresponding student record.

To let an Instructor see assigned-course data, add the instructor user to the course in Django admin.

### 6. Start the development server

```bash
python manage.py runserver
```

Open `http://127.0.0.1:8000/` and sign in.

## Environment Variables

| Variable | Required | Purpose |
| --- | --- | --- |
| `DJANGO_SECRET_KEY` | Yes | Django secret key |
| `DB_ENGINE` | No | Set to `postgresql` to use PostgreSQL |
| `DB_NAME` | No | PostgreSQL database name; default `student_outcome_db` |
| `DB_USER` | When using PostgreSQL | PostgreSQL username |
| `DB_PASSWORD` | When using PostgreSQL | PostgreSQL password |
| `DB_HOST` | No | PostgreSQL host; default `localhost` |
| `DB_PORT` | No | PostgreSQL port; default `5432` |

Use placeholder values in local configuration. Do not put real secrets in documentation or source control.

## PostgreSQL Configuration and SQLite Fallback

PostgreSQL is selected only when `DB_ENGINE=postgresql`. The connection uses `READ COMMITTED` isolation.

If `DB_ENGINE` is unset or set to any other value, Django uses SQLite. SQLite supports the application features that do not depend on PostgreSQL-only objects. The course PO report then calculates averages in Python with `calculate_po_score()`. Materialized-view tests are skipped unless the active database is PostgreSQL.

See [POSTGRESQL_SETUP.md](POSTGRESQL_SETUP.md) for the PostgreSQL setup steps used by this project.

## User Roles and Permissions

Roles are Django groups created by migrations. Authorization is enforced in views, not only in the interface.

| Role | Access summary |
| --- | --- |
| Admin | Full academic management, including students, courses, enrollments, grades, mappings, and reports. A superuser is treated as Admin. |
| Department Head | Department-wide viewing and reports. Can manage program outcomes, LO–PO mappings, and assessments. Cannot create or delete students, courses, or enrollments. |
| Instructor | Assigned-course learning outcomes, grades, Assessment–LO mappings, enrollments, and reports. Can create and edit learning outcomes and grades for assigned courses. Cannot manage assessments, students, courses, or enrollments. |
| Student | Own student record, enrolled courses, own enrollments, own grades, performance results, course PO reports, and own combined PO profile. |
| Viewer | Read-only access to shared academic lists and reports. Cannot create or edit records, and cannot open the combined PO profile. |

Additional isolation rules:

- Students see only their own student, enrollment, grade, course, and performance data.
- Instructors who are not Admin or Department Head see assigned-course grades, assessments, learning outcomes, and course PO reports. Enrollment lists for instructors who are not Admin are limited to assigned courses.
- Combined PO Profile is available to Student, Department Head, and Admin. Instructors and Viewers receive HTTP 403. A student who requests another student's profile through the URL or `student` query parameter also receives HTTP 403.
- Department Head and Admin can open any student's combined profile and use the student selector.

## Assessment–LO–PO Weighted Calculations

Scores are calculated in `students/services.py`. Missing grades are left out of both the numerator and the denominator. A recorded score of `0` is kept. If no measured contribution remains, the function returns `None`. Results are rounded to two decimal places.

### Learning Outcome score

For one enrollment and one learning outcome:

```text
LO score = Σ (grade × Assessment–LO weight) / Σ (Assessment–LO weights of graded assessments)
```

Example from the calculation tests: midterm `90` with weight `0.6` and project `80` with weight `0.4` produce `86.00`.

`Assessment.weight` is the course assessment percentage shown on the assessment list. LO calculation uses the Assessment–LO mapping weight, not that percentage.

### Course Program Outcome score

For one enrollment and one program outcome:

```text
PO score = Σ (LO score × LO–PO weight) / Σ (LO–PO weights of measured learning outcomes)
```

Only learning outcomes from the enrollment's course are included.

### Course PO report

For a selected course, the report lists mapped program outcomes, the number of students with a PO score, and the average of those scores. Students without a measured PO score are excluded from the average.

On PostgreSQL, the report reads precomputed rows from `course_po_report_mv`. On SQLite, it calculates the same averages in Python.

## Combined Student PO Profile

The Combined Student Program Outcome Profile shows every configured Program Outcome for one student across all enrolled courses.

The combined score is the weighted average of all measured LO scores mapped to that program outcome:

```text
Combined PO score = Σ (LO score × LO–PO weight) / Σ (LO–PO weights of measured learning outcomes)
```

The calculation:

- includes measured scores from every enrolled course;
- excludes missing LO scores from the numerator and denominator;
- preserves a valid score of zero;
- returns no score when the student has no enrollments or the outcome has no measured contribution.

The page shows the combined score, the number of contributing courses, and a progress bar. An unmeasured outcome is labeled separately from a measured score of zero.

Students see only their own profile. Department Head and Admin can select any student. The profile is available at `/students/combined-po-profile/`.

## CSV Grade Import

Admin and Instructor accounts can upload grades at `/students/grades/upload/`. Instructors can select assessments only from assigned courses.

The CSV file must:

- be a `.csv` file encoded as UTF-8;
- contain a header row with `student_number` and `score`;
- use a comma or semicolon delimiter.

The importer also accepts a comma as the decimal separator in the score field. Each student number must belong to a student enrolled in the selected assessment's course. Scores must be between 0 and 100, and a student number cannot appear twice.

If any row is invalid, no grades from that file are saved. If every row is valid, grades are created or updated in one transaction. `sample_grades.csv` shows the expected columns.

## Database Indexes and Materialized Views

### Index

`po_lo_lookup_idx` indexes `LearningOutcomeProgramOutcome` on `(program_outcome, learning_outcome)`. The model also defines unique constraints for course learning outcomes, enrollments, grades, and mappings.

`benchmark_indexes.py` is a local SQLite script that compares the indexed lookup with an unindexed lookup. It is not part of the automated test suite.

### Materialized view

On PostgreSQL, migration `0005_course_po_materialized_view` creates `course_po_report_mv` and a unique index on `(course_id, program_outcome_id)`. The view stores, for each course and program outcome, the number of students with a score and the average PO score.

Django signals refresh the view after commits that save or delete students, courses, enrollments, grades, assessments, outcomes, or mappings. SQLite skips view creation and uses the Python report path.

See [MATERIALIZED_VIEW.md](MATERIALIZED_VIEW.md) for the view design, refresh behavior, limitations, and the project's documented local benchmark notes.

## Turkish and English Language Support

English is the default language. Users can switch to Turkish with the EN / TR control on the login page and in the top bar.

- The selected language is stored in a cookie, so it remains after login and logout.
- The browser `Accept-Language` header is ignored.
- Interface text, form labels, validation messages, and CSV import errors are translated.
- User-entered records such as course names and outcome descriptions are displayed as stored.

If translation files are edited, compile them with:

```bash
python manage.py compilemessages
```

## Automated Testing

Run the full suite with:

```bash
python manage.py test
```

To run the suite against PostgreSQL:

```bash
DB_ENGINE=postgresql DB_NAME=student_outcome_db DB_USER=your_postgresql_username python manage.py test
```

Django creates a separate test database. The PostgreSQL materialized-view tests run only when the test database is PostgreSQL.

The suite covers:

- authentication and role existence;
- role-based access and data isolation;
- LO and PO calculation;
- combined PO calculation, missing grades, zero scores, and combined-profile permissions;
- CSV import success and rejection cases;
- transactional grade editing;
- English and Turkish page rendering;
- PostgreSQL materialized-view report results.

## CI/CD Workflows

### Continuous integration

`.github/workflows/ci.yml` runs on pushes and pull requests targeting `main`.

The job:

1. Checks out the repository.
2. Sets up Python 3.13.
3. Installs `requirements.txt`.
4. Runs `python manage.py test` with `DJANGO_SECRET_KEY` from GitHub secrets.

The workflow does not set `DB_ENGINE=postgresql` and does not start a PostgreSQL service. CI tests therefore use the SQLite fallback. PostgreSQL-only materialized-view tests are skipped in that environment.

### Continuous delivery

`.github/workflows/cd.yml` runs on pushes to `main` and can also be started manually.

The job:

1. Checks out the repository.
2. Sets up Python 3.13.
3. Installs dependencies.
4. Runs `python manage.py test`.
5. Creates `deployment/student-outcome-system.zip` with `git archive`.
6. Uploads that zip as the `student-outcome-system` artifact, retained for 7 days.

The workflow packages the repository. It does not deploy the application to a server.

## Test Data Generation

The management command `generate_data` creates sample academic records:

```bash
python manage.py generate_data
```

Optional arguments:

| Argument | Default |
| --- | --- |
| `--students` | 100 |
| `--courses` | 10 |
| `--program-outcomes` | 5 |
| `--learning-outcomes-per-course` | 3 |
| `--enrollments-per-student` | 3 |

The command creates or reuses records with identifiers such as `TEST000001` and `TST001`. It adds enrollments, Midterm/Project/Final assessments, Assessment–LO mappings, LO–PO mappings, and grades. It does not create user accounts or delete existing records. Run it only against a database where extra sample records are acceptable.

## Repository Structure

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
│   ├── permissions.py
│   ├── services.py
│   ├── signals.py
│   ├── urls.py
│   ├── views.py
│   └── test_*.py
├── benchmark_indexes.py
├── benchmark_materialized_view.py
├── MATERIALIZED_VIEW.md
├── POSTGRESQL_SETUP.md
├── manage.py
├── requirements.txt
└── sample_grades.csv
```

`db.sqlite3`, `.env`, and the local virtual environment are local files and are not required to be committed.
