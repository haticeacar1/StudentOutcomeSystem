# Student Outcome System

Student Outcome System (SOS) is a Django web application for recording academic data and calculating Learning Outcome (LO) and Program Outcome (PO) achievement. It supports course and enrollment management, assessment and grade entry, weighted outcome mapping, role-based login and access, instructor course isolation, grouped course grades, student versus class average comparison, bilingual pages, Light Mode and Dark Mode, CSV and PDF imports, and outcome reports.

**Live website:** [https://student-outcome-system.onrender.com](https://student-outcome-system.onrender.com)

This repository is the **CSE 311 Software Engineering / CSE 321 Data Systems** team project for team **girlpower** at Acıbadem University.

## Table of Contents

1. [Project Overview and Objectives](#1-project-overview-and-objectives)
2. [Team Information](#2-team-information)
3. [Complete Feature Overview](#3-complete-feature-overview)
4. [Technology Stack](#4-technology-stack)
5. [Production Deployment on Render](#5-production-deployment-on-render)
6. [System Architecture](#6-system-architecture)
7. [Database Design and Entity Relationships](#7-database-design-and-entity-relationships)
8. [Installation and Setup Instructions](#8-installation-and-setup-instructions)
9. [PostgreSQL Configuration](#9-postgresql-configuration)
10. [Environment Variables and Security](#10-environment-variables-and-security)
11. [Authentication, User Roles, Permissions, and Data Isolation](#11-authentication-user-roles-permissions-and-data-isolation)
12. [Role-Based Login](#12-role-based-login)
13. [Instructor Course Isolation](#13-instructor-course-isolation)
14. [Expanded Demo Dataset](#14-expanded-demo-dataset)
15. [Django Admin and User Management](#15-django-admin-and-user-management)
16. [Assessment–LO–PO Calculation Methodology](#16-assessmentlopo-calculation-methodology)
17. [Weighted Course Grades and Class Averages](#17-weighted-course-grades-and-class-averages)
18. [Grouped Course Grades](#18-grouped-course-grades)
19. [Student versus Class Average Comparison](#19-student-versus-class-average-comparison)
20. [Combined Student PO Profile](#20-combined-student-po-profile)
21. [Student Dashboard with Combined PO Performance Chart](#21-student-dashboard-with-combined-po-performance-chart)
22. [Department Performance Dashboard and Course Comparisons](#22-department-performance-dashboard-and-course-comparisons)
23. [CSV Bulk Grade Import and Transaction Rollback](#23-csv-bulk-grade-import-and-transaction-rollback)
24. [PDF Program Outcome Import](#24-pdf-program-outcome-import)
25. [Turkish and English Language Support](#25-turkish-and-english-language-support)
26. [Application-Wide Dark Mode](#26-application-wide-dark-mode)
27. [PostgreSQL Materialized Views and Refresh Mechanisms](#27-postgresql-materialized-views-and-refresh-mechanisms)
28. [Database Indexes, Table Measurements, and Performance Benchmarks](#28-database-indexes-table-measurements-and-performance-benchmarks)
29. [Transactions and Isolation](#29-transactions-and-isolation)
30. [Automated Testing](#30-automated-testing)
31. [GitHub Actions CI/CD](#31-github-actions-cicd)
32. [Project Structure](#32-project-structure)
33. [Known Limitations and Future Improvements](#33-known-limitations-and-future-improvements)

## 1. Project Overview and Objectives

SOS stores students, courses, enrollments, assessments, grades, learning outcomes, and program outcomes in a relational database. Assessment–LO and LO–PO mappings carry numeric weights so that recorded grades can be converted into LO and PO achievement scores. Separately, assessment percentage weights are used to calculate weighted course grades and class averages.

The main objectives are:

- Keep academic records in a structured relational schema with uniqueness and range constraints.
- Calculate LO scores, course-level PO scores, combined student PO scores, and department-wide PO averages from measured grades and mapping weights.
- Present weighted course grades, class averages, and student versus class comparisons without exposing other students' identities on student-facing pages.
- Present outcome results on student, course, combined-profile, and department dashboards.
- Restrict pages and records by role, including instructor access limited to assigned courses.
- Provide English and Turkish interfaces and Light Mode and Dark Mode.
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

- Role-based login with Student, Instructor, and Department Head profile cards, plus secondary Admin and Viewer access.
- Session-based login and logout. Unauthenticated users are redirected to the login page.
- Role-based authorization for Admin, Instructor, Student, Department Head, and Viewer, enforced in views as well as in the interface.
- Create, list, edit, and delete workflows for students, courses, enrollments, outcomes, mappings, assessments, and grades, according to role.
- Instructor course isolation so instructors see only assigned courses and the academic records that belong to those courses.
- Role-scoped dashboard counts.
- Student dashboard chart of the signed-in student's combined PO scores.
- Grouped course grades with assessment weights, missing-grade labels, weighted course averages, and class average rows.
- Student versus class average comparison with assessment scores, class averages, differences, status labels, and a grouped bar chart.
- Student performance results for a selected enrollment, including LO scores, PO scores, and progress bars.
- Course PO achievement report with contributing student counts and average scores.
- Combined Student Program Outcome Profile across all enrolled courses.
- Department Performance Dashboard with department-wide PO averages, highest and lowest outcomes, a bar chart, and course-level comparison.
- CSV grade import for one assessment, with NaN and non-finite score rejection, malformed-file handling, and full-file rollback when any row is invalid.
- Invalid report query identifiers return HTTP 404 instead of a server error.
- Enrollment reassignment is blocked while grades exist for that enrollment.
- PDF program outcome import for Admin and Department Head accounts, including official Acıbadem OBS numbered lists.
- Assessment weight validation so a course total cannot exceed 100%.
- Transactional grade editing that keeps the previous score if validation fails.
- English and Turkish language switcher.
- Application-wide Light Mode and Dark Mode with a persistent theme preference.
- PostgreSQL index `po_lo_lookup_idx` and materialized view `course_po_report_mv`.
- Automated tests and GitHub Actions workflows.
- Hosted Render deployment at [https://student-outcome-system.onrender.com](https://student-outcome-system.onrender.com), served by Gunicorn over HTTPS.
- Optional `generate_data` management command for sample academic records.
- `seed_second_instructor_demo` management command for the two-instructor demonstration dataset.

## 4. Technology Stack

| Layer | Technology |
| --- | --- |
| Language | Python 3.13 recommended, matching CI |
| Web framework | Django 6.1.2 |
| Database | PostgreSQL, with SQLite fallback |
| PostgreSQL driver | `psycopg[binary]` 3.3.10 |
| Production database URL parsing | `dj-database-url` 3.2.0 |
| Environment loading | `python-dotenv` 1.2.4 |
| PDF text extraction | `pypdf` 6.21.4 |
| Production WSGI server | Gunicorn 27.0.1 |
| Production static files | WhiteNoise 6.12.0 |
| Frontend | Django templates, HTML, CSS custom properties, and a small amount of JavaScript |
| Charts | CSS progress bars and grouped comparison bars driven by calculated scores |
| Authentication | Django users, groups, sessions, login-required middleware, and role-validated login |
| Localization | Django i18n with `locale/tr/LC_MESSAGES/django.po` and `django.mo` |
| Theme preference | Browser `localStorage` key `sos-theme` |
| Hosting | Render web service and hosted PostgreSQL |
| CI | GitHub Actions tests on `main` |
| Artifact packaging | GitHub Actions CD zip artifact; this workflow does not deploy the live site |

Exact package versions are listed in `requirements.txt`. GitHub Actions uses Python 3.13, which is the recommended local version. The locally verified PostgreSQL test run documented in this README used the project virtual environment.

## 5. Production Deployment on Render

The live application is available at:

**[https://student-outcome-system.onrender.com](https://student-outcome-system.onrender.com)**

SOS is deployed on Render as a free web service with a free hosted PostgreSQL database in the Frankfurt region. The service is defined in `render.yaml`. After pull request #35 was merged into `main`, the live site served the merged application, including the later stability, translation, and PDF-import fixes.

Verified live behavior:

- `https://student-outcome-system.onrender.com/login/` returns HTTP 200 over HTTPS.
- Plain HTTP requests are redirected to HTTPS with HTTP 301.
- HTTPS responses include HSTS, `X-Frame-Options: DENY`, `X-Content-Type-Options: nosniff`, and `Referrer-Policy: same-origin`.
- Unauthenticated requests to `/` redirect to `/login/`.
- The six demonstration accounts can sign in with the role that matches each account.
- Production academic counts match the local demonstration dataset: 20 students, 6 courses, 120 enrollments, 18 assessments, 360 grades, 24 learning outcomes, 11 program outcomes, 54 Assessment–LO mappings, 48 LO–PO mappings, and 34 materialized-view rows.
- Malformed report identifiers such as `?course=abc` return HTTP 404.
- The Turkish instructor dashboard shows **Öğrencileri Görüntüle** and **ÖÇ-PÇ Eşleştirmesi**.
- The PDF upload page documents numbered Acıbadem OBS outcome lists.

### Runtime and build

Render builds the service with `build.sh`:

1. Install `requirements.txt`.
2. Run `python manage.py collectstatic --no-input`.
3. Run `python manage.py migrate --no-input`.

The start command is:

```bash
gunicorn config.wsgi:application --bind 0.0.0.0:$PORT --workers 2 --timeout 120
```

WhiteNoise serves collected static files. Render sets `RENDER=true` in the service environment. When that flag is present, Django forces `DEBUG` off, requires `DATABASE_URL`, enables HTTPS redirects, and marks session and CSRF cookies as secure.

### Automatic deployment from `main`

Render deploys the web service automatically from the GitHub `main` branch. A push or merge to `main` starts a new Render build and deploy.

GitHub Actions is a separate pipeline:

- CI runs the PostgreSQL test suite on pushes and pull requests targeting `main`.
- CD runs tests on SQLite, then uploads `student-outcome-system.zip` as a 7-day artifact.
- CD does **not** deploy the live Render site. A successful CD artifact upload is not the production deployment.

See [Section 31](#31-github-actions-cicd).

### Production configuration without secrets

Production secrets stay in Render environment variables. They are not stored in this repository and are not documented here.

| Setting | Production behavior |
| --- | --- |
| `DJANGO_SECRET_KEY` | Generated by Render. Required. |
| `DJANGO_DEBUG` | Set to `False` in `render.yaml`. Render also forces debug off. |
| `DATABASE_URL` | Injected from the hosted PostgreSQL database. Required on Render. |
| `WEB_CONCURRENCY` | `2` |
| `RENDER` | Set by Render. Enables production security settings. |
| `RENDER_EXTERNAL_HOSTNAME` | Set by Render. Added to `ALLOWED_HOSTS` and HTTPS CSRF trusted origins. |
| `DJANGO_ALLOWED_HOSTS` | Optional extra hosts. Local defaults remain `localhost,127.0.0.1,[::1]`. |
| `DJANGO_CSRF_TRUSTED_ORIGINS` | Optional extra HTTPS origins. |

On Render, Django connects with `dj_database_url`, requires SSL, and keeps `READ COMMITTED` isolation. Local development can still use `DB_ENGINE=postgresql` with the discrete `DB_*` variables, or SQLite when PostgreSQL is not configured.

This README does not include production passwords, the production database URL, or the Django secret key.

### Render free-tier limitations

`render.yaml` selects Render free plans. Render documents these free-tier limits:

- A free web service spins down after 15 minutes without inbound traffic. The next request can take about one minute while the service starts again.
- Free web services use an ephemeral filesystem. Local files written on the instance are lost on redeploy, restart, or spin-down. Academic records must stay in PostgreSQL.
- Each workspace receives 750 free instance hours per calendar month.
- A free Render PostgreSQL database expires 30 days after creation. After expiry there is a 14-day grace period to upgrade before Render deletes the database.
- Free PostgreSQL is limited to 1 GB, one free database per workspace, no backups, and no managed connection pooling.
- Render states that free instances are not intended for production applications. This hosted SOS deployment is a demonstration service on those free plans.

## 6. System Architecture

The project is a single Django application:

- `config/` contains settings, URL routing, and WSGI/ASGI entry points. On Render, Gunicorn serves `config.wsgi:application`.
- `students/` contains models, forms, views, permissions, calculation services, CSV import, PDF import, templates, signals, middleware, context processors, and tests.
- `students/services.py` calculates LO scores, course PO scores, combined student PO scores, department performance aggregates, weighted course averages, grouped course grade cards, and student versus class average reports.
- `students/permissions.py` checks Django groups and raises `PermissionDenied` for unauthorized views. It also identifies course-scoped instructors.
- `students/forms.py` includes `RoleLoginForm`, which validates the selected login role after credentials succeed.
- `students/csv_import.py` validates and saves bulk grades.
- `students/pdf_import.py` extracts program outcomes from text-based PDF files.
- `students/signals.py` refreshes the PostgreSQL materialized view after relevant model changes.
- `students/middleware.py` activates the language stored by the language switcher and ignores the browser `Accept-Language` header.
- `students/context_processors.py` exposes role flags used by templates.
- `locale/` stores Turkish translations.
- Templates extend `students/templates/students/base.html`, which provides the sidebar, theme toggle, language switcher, and shared layout.
- The login page uses `students/templates/registration/login.html`, `students/static/students/app.css`, and `students/static/students/login.css`.

Request flow:

1. The theme boot script reads `localStorage` and sets `data-theme` on `<html>` before stylesheets load.
2. Login-required middleware sends anonymous users to `/login/`.
3. The login form authenticates the username and password, then checks that the selected role matches the account.
4. After login, the view checks the user's role.
5. Querysets are filtered for Student accounts and for course-scoped Instructor accounts.
6. Outcome pages call the calculation services. On PostgreSQL, the course PO report and the department course comparison read `course_po_report_mv`.
7. Grade pages call the weighted course-average helpers. Those helpers use `Assessment.weight`, not Assessment–LO mapping weights.

Authentication request flow:

1. The user opens `/login/` and selects Student, Instructor, or Department Head, or uses the secondary Admin or Viewer sign-in control.
2. The form posts the username, password, selected role, and CSRF token.
3. Django authenticates the credentials. Invalid credentials return a generic error and do not disclose role information.
4. If credentials are valid but no role was selected, login is rejected.
5. If credentials are valid but the account is not authorized for the selected role, login is rejected with a role-mismatch warning and no session is created.
6. A matching role creates a Django session and redirects to the dashboard.
7. Logout ends the session. The selected language cookie and theme preference remain in the browser.

## 7. Database Design and Entity Relationships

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
- A course may have many instructors through `Course.instructors`. The relationship is stored in `students_course_instructors`.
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

### Current PostgreSQL demonstration dataset

The counts below were queried from the local PostgreSQL database `student_outcome_db` after the six-course demonstration dataset was in place. The same counts, and the same grade checksum, were also verified on the hosted Render PostgreSQL database used by [https://student-outcome-system.onrender.com](https://student-outcome-system.onrender.com).

| Entity | Table or relation | Verified count |
| --- | --- | ---: |
| Students | `students_student` | 20 |
| Courses | `students_course` | 6 |
| Demo instructor accounts | `demo_instructor`, `demo_instructor2` | 2 |
| Course–Instructor links | `students_course_instructors` | 6 |
| Enrollments | `students_enrollment` | 120 |
| Assessments | `students_assessment` | 18 |
| Grades | `students_grade` | 360 |
| Learning Outcomes | `students_learningoutcome` | 24 |
| Program Outcomes | `students_programoutcome` | 11 |
| Assessment–LO mappings | `students_assessmentlearningoutcome` | 54 |
| LO–PO mappings | `students_learningoutcomeprogramoutcome` | 48 |
| User accounts | `auth_user` | 6 |
| Materialized view rows | `course_po_report_mv` | 34 |

The six user accounts are `demo_admin`, `demo_head`, `demo_instructor`, `demo_instructor2`, `demo_student`, and `testuser`. `demo_admin` is a superuser. The Instructor group currently contains three users: the two demonstration instructors and `testuser`. Each demonstration course has 20 enrollments, 3 assessments, and 4 learning outcomes.

The earlier four-course demonstration dataset is no longer the current local dataset. Current course codes are stored with a space, for example `CSE 301` and `MAT 112`.

## 8. Installation and Setup Instructions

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

For PostgreSQL, follow [Section 9](#9-postgresql-configuration) and [POSTGRESQL_SETUP.md](POSTGRESQL_SETUP.md). If `DATABASE_URL` is set, Django uses that URL. Otherwise, if `DB_ENGINE` is not set to `postgresql`, the application uses SQLite at `db.sqlite3`. Production on Render requires `DATABASE_URL`.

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

Open `http://127.0.0.1:8000/` and sign in. Select the role that matches the account.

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

The two-instructor demonstration dataset is described in [Section 14](#14-expanded-demo-dataset). That command is separate from `generate_data`.

## 9. PostgreSQL Configuration

Local PostgreSQL is selected when `DATABASE_URL` is unset and `DB_ENGINE=postgresql`. If `DATABASE_URL` is set, Django uses that URL instead. Create a database, then set the connection variables.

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

If `DATABASE_URL` is unset and `DB_ENGINE` is unset or set to any other value, Django uses SQLite. SQLite supports the application features that do not depend on PostgreSQL-only objects. The course PO report and the department course comparison then calculate averages in Python. Materialized-view tests are skipped unless the active database is PostgreSQL. On Render, `DATABASE_URL` is required and SQLite is not used.

See [POSTGRESQL_SETUP.md](POSTGRESQL_SETUP.md) for the PostgreSQL setup notes used by this project.

## 10. Environment Variables and Security

| Variable | Required | Purpose |
| --- | --- | --- |
| `DJANGO_SECRET_KEY` | Yes | Django secret key |
| `DJANGO_DEBUG` | No | Enables debug mode when set to `1`, `true`, `yes`, or `on`. Default is off. |
| `DJANGO_ALLOWED_HOSTS` | No | Comma-separated host list. Default is `localhost,127.0.0.1,[::1]`. |
| `DATABASE_URL` | On Render | Hosted PostgreSQL connection URL. Required when `RENDER` is enabled. Takes precedence over the discrete `DB_*` variables. |
| `DB_ENGINE` | No | Set to `postgresql` to use local PostgreSQL when `DATABASE_URL` is unset |
| `DB_NAME` | No | PostgreSQL database name; default `student_outcome_db` |
| `DB_USER` | When using local PostgreSQL | PostgreSQL username |
| `DB_PASSWORD` | No | PostgreSQL password. May be empty when local PostgreSQL authentication does not require a password. Default is an empty string. |
| `DB_HOST` | No | PostgreSQL host; default `localhost` |
| `DB_PORT` | No | PostgreSQL port; default `5432` |
| `DJANGO_CSRF_TRUSTED_ORIGINS` | No | Comma-separated HTTPS origins trusted for CSRF. Render also adds `https://$RENDER_EXTERNAL_HOSTNAME`. |
| `RENDER` | Set by Render | Enables production security settings and requires `DATABASE_URL`. |
| `RENDER_EXTERNAL_HOSTNAME` | Set by Render | Public Render hostname, added to allowed hosts and CSRF trusted origins. |
| `WEB_CONCURRENCY` | No | Gunicorn worker count on Render; `render.yaml` sets `2`. |
| `DEMO_INSTRUCTOR2_PASSWORD` | Only when creating `demo_instructor2` | Local password used by `seed_second_instructor_demo` if that user does not already exist |

Security notes:

- Keep `DJANGO_SECRET_KEY`, `DATABASE_URL`, database credentials, and demonstration passwords out of source control.
- Use placeholder values in documentation and local examples.
- `.env` and `.env.*` are ignored by Git.
- Database backups are local operational files and should not be committed.
- `DEBUG` defaults to off unless `DJANGO_DEBUG` is explicitly enabled. On Render, debug stays off even if that variable is mis-set.
- Passwords are stored with Django's authentication system. This README does not document any account passwords.
- Login role selection does not change the roles stored on the user account.
- Production secrets are stored in Render environment variables, not in Git.

## 11. Authentication, User Roles, Permissions, and Data Isolation

Authentication uses Django sessions. Login is at `/login/` and logout is at `/logout/`. After login, users are sent to the dashboard. `LoginRequiredMiddleware` protects application pages. The language switcher remains available without authentication.

Roles are Django groups created by migrations. Authorization is enforced in views, not only in the interface. A superuser is treated as Admin. Templates hide actions the current role cannot use, but a hidden button is not the authorization control. Direct URL access and manipulated form or query values are checked again in the view.

The experimental Department Head management enhancement was cancelled and reverted. Department Head accounts do not create student accounts, instructor accounts, courses, or enrollments in the SOS pages.

| Role | Access summary |
| --- | --- |
| Admin | Full academic management, including students, courses, enrollments, grades, mappings, PDF import, grouped grades, class-average comparison, and reports. |
| Department Head | Department-wide viewing and reports. Can manage program outcomes, PDF import, LO–PO mappings, and assessments. Can view grouped grades and class-average comparisons for every course. Cannot create or delete students, courses, or enrollments, and cannot create, edit, or delete grades. |
| Instructor | Assigned-course learning outcomes, grades, Assessment–LO mappings, CSV import, enrollments, grouped grades, class-average comparison, and reports. Can create and edit learning outcomes and grades for assigned courses. Cannot manage assessments, students, courses, enrollments, program outcomes, LO–PO mappings, or PDF import. |
| Student | Own student record, enrolled courses, own enrollments, own grouped grades, own class-average comparison, performance results, course PO reports, own combined PO profile, and own dashboard PO chart. |
| Viewer | Read-only access to shared academic lists, grouped grades, and most reports. Cannot create or edit records, and cannot open the combined PO profile, the department dashboard, or the class-average comparison. |

### Permission matrix

| Action | Admin | Department Head | Instructor | Student | Viewer |
| --- | --- | --- | --- | --- | --- |
| View dashboard | Yes | Yes | Assigned-course totals | Own totals and PO chart | Department-wide totals |
| List students, courses, enrollments, assessments, outcomes, mappings, grades | Yes | Yes | Assigned courses only | Own records only | Yes, read-only |
| Create, edit, or delete students, courses, or enrollments | Yes | No | No | No | No |
| Create, edit, or delete program outcomes, LO–PO mappings, or assessments | Yes | Yes | No | No | No |
| Upload program outcomes from PDF | Yes | Yes | No | No | No |
| Create, edit, or delete learning outcomes | Yes | No | Assigned courses | No | No |
| Create, edit, or delete grades, or import grades from CSV | Yes | No | Assigned courses | No | No |
| Create, edit, or delete Assessment–LO mappings | Yes | No | Assigned courses | No | No |
| View grouped course grades | All courses | All courses | Assigned courses | Own enrolled courses | All courses, read-only |
| Open student versus class average comparison | Any course and enrolled student | Any course and enrolled student | Assigned courses and enrolled students | Own enrolled courses only | No |
| Open Combined PO Profile | Any student | Any student | No | Own profile only | No |
| Open Department Performance Dashboard | Yes | Yes | No | No | No |

Additional isolation rules:

- Students see only their own student, enrollment, grade, course, and performance data.
- A student who requests another student's grades, class-average comparison, or combined profile through the URL or query parameters receives HTTP 403.
- Course-scoped instructors see assigned-course students, courses, enrollments, assessments, grades, learning outcomes, Assessment–LO mappings, LO–PO mappings, performance results, grouped grades, class-average comparisons, and course PO reports.
- Instructors who open another instructor's course record by direct URL receive HTTP 403 or HTTP 404, depending on the view. Manipulated CSV assessment identifiers for another course are rejected.
- Department Head and Admin retain access to all six demonstration courses.
- Combined PO Profile is available to Student, Department Head, and Admin. Instructors and Viewers receive HTTP 403.
- Department Performance Dashboard is available only to Admin and Department Head.
- PDF program outcome upload is available only to Admin and Department Head. A Student request receives HTTP 403.
- Viewer accounts can open grouped grades but cannot use grade create, edit, delete, or CSV import actions.

Frontend visibility follows the same role split. For example, Add Grade and CSV import controls appear only for Admin and Instructor accounts, while Program Outcome and assessment management controls appear only for Admin and Department Head accounts. Backend checks still reject unauthorized requests if those URLs are opened directly.

## 12. Role-Based Login

The login page at `/login/` uses three clickable profile cards: Student, Instructor, and Department Head. Admin and Viewer accounts use the secondary **Admin or Viewer sign in** control.

Login behavior:

- The selected card updates the login heading, for example **Student Login** or **Department Head Login**.
- The form requires a role selection. Valid credentials without a selected role are rejected.
- After credentials succeed, `RoleLoginForm` checks the selected role against the account's Django groups.
- A Student account cannot sign in through the Instructor, Department Head, or Admin/Viewer choices, even when the username and password are correct.
- The same mismatch check applies to the other roles.
- A mismatch returns a clear warning: the account is not authorized for the selected login role.
- Invalid credentials return a generic invalid-login message and do not disclose the account's role.
- Successful login creates a Django session. Logout ends that session.
- Login does not add, remove, or change role groups.
- The login page, headings, role labels, and warning messages are available in English and Turkish.

The login page also includes the theme toggle and the EN / TR language switcher.

## 13. Instructor Course Isolation

Instructor assignment is stored on the existing `Course.instructors` many-to-many relationship. An instructor who is not also Admin, Department Head, or Viewer is treated as a course-scoped instructor.

Isolation rules:

- Course-scoped instructors see only assigned courses in course lists, dashboards, assessments, grades, enrollments, learning outcomes, mappings, performance results, grouped grades, class-average comparison, and course PO reports.
- Student lists for those instructors include only students enrolled in assigned courses.
- Learning outcome, grade, Assessment–LO, and CSV actions check that the target course is assigned to the instructor.
- Department Head and Admin accounts see every course, including courses assigned to different instructors.
- Student accounts continue to see every course they are enrolled in, even when those courses belong to different instructors.

Backend authorization is independent of the visible navigation. Opening another instructor's course, grade, mapping, or assessment URL directly is rejected. Changing a CSV assessment identifier to an unassigned course is also rejected.

The demonstration scenario uses two instructors with disjoint course sets. See [Section 14](#14-expanded-demo-dataset).

## 14. Expanded Demo Dataset

The current local demonstration dataset contains six courses and two demonstration instructors. These records are illustrative project data. They are not official university curriculum records, official class lists, or official grade reports.

| Instructor account | Assigned demonstration courses |
| --- | --- |
| `demo_instructor` | `CSE 301` Computer Architecture; `CSE 311` Software Engineering; `CSE 321` Data Systems; `CSE 331` Exploratory Data Analysis |
| `demo_instructor2` | `CSE 102` Programming Practice; `MAT 112` Calculus II |

Department Head and Admin accounts can access all six courses. `demo_instructor` cannot open `CSE 102` or `MAT 112`. `demo_instructor2` cannot open the original four courses.

Each demonstration course currently has:

- 20 enrolled demonstration students;
- Midterm, Project, and Final assessments weighted 30%, 30%, and 40%;
- 4 learning outcomes;
- Assessment–LO and LO–PO mappings;
- recorded grades for the enrolled students.

The stored course codes include a space. Compact forms such as `CSE311` are accepted by the materialized-view benchmark script, which resolves them to the stored code.

### Second-instructor seeding command

```bash
export DEMO_INSTRUCTOR2_PASSWORD='replace-with-a-local-demo-password'
python manage.py seed_second_instructor_demo
```

The command:

- creates `demo_instructor2` only when that user does not already exist, and only if `DEMO_INSTRUCTOR2_PASSWORD` is set;
- refuses to continue if `demo_instructor2` already exists with a different role;
- requires `demo_instructor` to exist and to remain assigned only to `CSE 301`, `CSE 311`, `CSE 321`, and `CSE 331`;
- creates or reuses `CSE 102` and `MAT 112` without overwriting a conflicting existing course code;
- assigns those two courses only to `demo_instructor2`;
- enrolls the existing students and creates demonstration learning outcomes, mappings, assessments, and deterministic illustrative grades;
- leaves existing academic records unchanged when matching demonstration rows already exist;
- refreshes `course_po_report_mv` on PostgreSQL after a successful run.

Safety checks and limitations:

- The command stops if no students exist or if fewer than 11 program outcomes are present.
- It stops if the original instructor assignments are not the expected four courses.
- It stops if `CSE 102` or `MAT 112` is already assigned to another instructor.
- It does not create the original four-course dataset, the original demonstration students, or the other demonstration user accounts.
- It does not print or document the password. Set the environment variable locally and do not commit it.
- Re-running the command is intended to be safe on the demonstration database, but it is not a general data-reset tool.
- Generated scores are deterministic demonstration values, not official assessment results.

## 15. Django Admin and User Management

The application uses Django's built-in Admin Panel at `/admin/`. There is no custom user-management interface in the SOS pages.

Django Admin access requires an active staff account: the user must have both `is_active` and `is_staff` set. A superuser account meets this requirement. After login, Django model-level permissions determine which add, change, delete, and view operations are available. Superusers receive all model permissions. Other staff users receive only the permissions assigned to their account or groups.

Django admin is used to:

- Create and edit user accounts.
- Assign users to role groups.
- Set the active, staff, and superuser flags that control Admin Panel access.
- Assign instructors to courses.
- Inspect or edit registered academic models.

The SOS student form can link an existing user to a student record. SOS role groups control application pages. Those application roles are separate from Django Admin staff status and model-level permissions.

## 16. Assessment–LO–PO Calculation Methodology

Scores are calculated in `students/services.py`. Missing grades are left out of both the numerator and the denominator. A recorded score of `0` is kept. If no measured contribution remains, the function returns `None`. Results are rounded to two decimal places.

`Assessment.weight` is the course assessment percentage shown on the assessment list. LO calculation uses the Assessment–LO mapping weight, not that percentage. Weighted course grades, described in [Section 17](#17-weighted-course-grades-and-class-averages), use `Assessment.weight` and are a separate calculation from LO and PO scores.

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

## 17. Weighted Course Grades and Class Averages

Weighted course averages are calculated by `calculate_weighted_course_average()` in `students/services.py`. This calculation is independent of Assessment–LO–PO achievement scores.

```text
Weighted course average = Σ (assessment score × Assessment.weight) / Σ (Assessment.weight of measured assessments with weight > 0)
```

Rules:

- Missing grades are excluded from both the numerator and the denominator.
- A recorded score of `0` is included.
- Assessments with a weight of `0` can still be displayed, but they do not contribute to the weighted average.
- If no positively weighted measured assessment remains, the average is `None` and the page shows `N/A`.
- If some assessments are ungraded, or the course assessment weights do not total 100% within the configured tolerance, the average is labeled provisional.
- Results are rounded to two decimal places.

Class assessment averages use recorded scores only. The class course average is the equal-weighted mean of enrolled students' weighted course averages. It is not the weighted average of the class assessment averages.

These grade calculations answer a different question from LO and PO scores. A weighted course average summarizes assessment percentages. An LO or PO score summarizes mapping weights between assessments, learning outcomes, and program outcomes.

## 18. Grouped Course Grades

The grade page at `/students/grades/` groups records by course instead of showing one flat grade list. Each course is shown as an expandable card.

Student view:

- One card per enrolled course.
- Assessments are ordered as Midterm, Project, Final, then any additional configured assessments by name and identifier.
- Each row shows the assessment name, percentage weight, and the student's score.
- Missing grades are shown as `N/A`. A recorded zero remains visible.
- The card shows the student's weighted course average.

Staff view, used by Admin, Department Head, Instructor, and Viewer:

- One card per accessible course.
- One row per enrolled student, with a column for each assessment.
- Assessment weights appear under the column headings.
- A class average row shows the class average for each assessment and the class course average.
- Admin and Instructor accounts can open edit and delete actions from a recorded grade cell. Department Head and Viewer accounts see the scores without those actions.

Filters:

- Students can filter by enrolled course.
- Staff roles can filter by course and by student.
- A staff filter cannot select a student who is outside the chosen course.
- A student cannot request another student's grades through the `student` query parameter.

The grade page does not provide a separate assessment dropdown. Assessments appear as rows or columns inside each course card. The assessment list page has its own search box.

Existing grade management permissions are unchanged. Admin and Instructor accounts can add, edit, and delete grades and can import grades from CSV. Instructors remain limited to assigned courses. Department Head, Student, and Viewer accounts can view grouped grades according to their isolation rules, but they cannot change grades.

## 19. Student versus Class Average Comparison

The comparison page is available at `/students/my-grades-vs-class-average/`. Students see **My Grades vs Class Average**. Admin, Instructor, and Department Head accounts see **Student vs Class Average**. Viewer accounts cannot open the page.

The report compares one student and one course. It shows:

- the student's assessment scores;
- the class average of recorded scores for each assessment;
- assessment weights;
- the difference between the student score and the class average;
- above-average, below-average, or equal status;
- the student's weighted course average and the class course average;
- a grouped bar chart of student scores against class averages;
- a comparison table.

Missing-grade handling:

- Missing student grades and missing class averages are labeled separately from zero.
- Class averages use recorded scores only.
- Incomplete grades, incomplete class contribution, or assessment weights that do not total 100% are labeled provisional.
- Empty bars in the chart indicate unmeasured results, not a score of zero.

Access rules:

- A student can compare only their own scores, and only for enrolled courses.
- An instructor can select assigned courses and students enrolled in the selected course.
- Department Head and Admin can select any course and any student enrolled in that course.
- Direct URL changes cannot open an unenrolled course or another student's comparison for a Student account.
- The report does not include other students' names or individual grades.

## 20. Combined Student PO Profile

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

## 21. Student Dashboard with Combined PO Performance Chart

Users with the Student role see a dashboard chart titled **My Program Outcome Performance**. The chart uses `get_combined_po_profile()` and shows the signed-in student's combined PO scores across enrolled courses.

Chart behavior:

- All configured program outcomes are listed, including unmeasured outcomes.
- Measured scores use horizontal bars on a 0–100 scale.
- Unmeasured outcomes are shown as `N/A` with an empty bar, not as zero.
- A valid score of zero is preserved.
- A linked student can open the Combined PO Profile from the dashboard.

Other roles keep the original recorded-activity chart of database counts. Dashboard totals remain scoped to the signed-in role: department-wide for Admin, Department Head, and Viewer; assigned-course totals for Instructor; own records for Student.

## 22. Department Performance Dashboard and Course Comparisons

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

## 23. CSV Bulk Grade Import and Transaction Rollback

Admin and Instructor accounts can upload grades at `/students/grades/upload/`. Instructors can select assessments only from assigned courses.

The CSV file must:

- be a `.csv` file encoded as UTF-8;
- contain a header row with `student_number` and `score`;
- use a comma or semicolon delimiter.

The importer also accepts a comma as the decimal separator in the score field. Each student number must belong to a student enrolled in the selected assessment's course. Scores must be finite numbers between 0 and 100, and a student number cannot appear twice. Values such as `nan`, `NaN`, `inf`, `-inf`, and `Infinity` are rejected.

Malformed CSV content, including broken quoting, is rejected with a read error and does not save grades. Oversized fields are also rejected without writing grades.

If any row is invalid, no grades from that file are saved. If every row is valid, grades are created or updated in one database transaction. If a write fails after some rows have been applied inside that transaction, the whole import rolls back and previously stored scores remain unchanged. Uploading the same valid file again updates existing grades for that assessment. `sample_grades.csv` shows the expected columns.

On PostgreSQL, a successful CSV import suppresses per-row materialized-view refreshes and then refreshes `course_po_report_mv` once after commit. A failed import does not refresh the view. A verified 50-row import triggered exactly one refresh.

## 24. PDF Program Outcome Import

Admin and Department Head accounts can upload program outcomes at `/students/program-outcomes/upload/`. Students, Instructors, and Viewers cannot open this page.

The importer uses `pypdf` to extract text. The PDF must contain extractable text in the supported format. Scanned image-only PDFs are not supported, and the importer does not perform OCR.

Supported entry formats include lines that begin with `PO`, `PÇ`, `PY`, `P.O.`, `Program Outcome`, `Program Çıktısı`, or `Program Yeterliliği`, followed by a numeric code. Optional separators include `:`, `.`, `)`, and `-`. Official Acıbadem OBS program outcome lists that use numbered rows are also supported when the extracted text contains a recognized OBS heading such as `Program Learning Outcomes` or `Program Öğrenme Çıktıları`. Examples:

```text
PO1: Apply engineering knowledge.
PO2: Analyze and solve engineering problems.
PÇ1. Mühendislik bilgisi
1 Gain adequate knowledge in mathematics, science and related engineering.
```

A numbered list without a recognized OBS heading is rejected.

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

Automated tests cover successful import, duplicate skipping, missing descriptions with rollback, OBS numbered English and Turkish lists, rejection of numbered lists without an OBS heading, Department Head access, and Student denial. PDF import was also manually verified for successful creation, duplicate handling, conflicting descriptions, rollback, and student access restrictions. The live PDF upload page includes the OBS numbered-list note.

## 25. Turkish and English Language Support

English is the default language. Users can switch to Turkish with the EN / TR control on the login page and in the top bar.

- The selected language is stored in a cookie, so it remains after login and logout.
- The browser `Accept-Language` header is ignored.
- Interface text, form labels, validation messages, CSV import errors, PDF import messages, login role labels, dashboard action labels, mapping labels, and theme-toggle labels are translated.
- Dashboard labels such as **View Students** and **LO-PO Mapping** are shown in Turkish as **Öğrencileri Görüntüle** and **ÖÇ-PÇ Eşleştirmesi**.
- User-entered records such as course names and outcome descriptions are displayed as stored.
- The live site was verified in Turkish: the instructor dashboard no longer left those labels in English.

If translation files are edited, compile them with:

```bash
python manage.py compilemessages
```

## 26. Application-Wide Dark Mode

SOS supports Light Mode and Dark Mode across the login page and the authenticated application.

Theme behavior:

- A sun/moon toggle sits beside the EN / TR language switcher.
- The theme changes immediately, without reloading the page.
- The selected theme is stored in browser `localStorage` under `sos-theme`.
- The preference remains after navigation, page refresh, login, and logout.
- First-time visitors see Light Mode.
- `theme_boot.html` runs before the stylesheets and sets `data-theme` so the page does not flash the opposite theme while loading.

Implementation:

- `students/templates/students/includes/theme_boot.html` applies the stored theme.
- `students/templates/students/includes/theme_toggle.html` renders the accessible toggle button.
- `students/templates/students/includes/theme_script.html` switches the theme and updates the button label.
- `students/static/students/app.css` defines shared CSS custom properties on `:root` and overrides them in `html[data-theme="dark"]`.
- `students/static/students/login.css` styles the role cards with the same theme variables.

Dark Mode uses a navy and slate palette consistent with the existing SOS branding:

| Token | Dark Mode value |
| --- | --- |
| Main background | `#0f172a` |
| Cards and panels | `#1e293b` |
| Primary text | `#f1f5f9` |
| Secondary text | `#94a3b8` |
| Borders | `#334155` |
| Primary accent | accessible blue tones |

Light Mode keeps the original light surfaces, dark text, and navy sidebar. Theme variables are reused by dashboards, tables, forms, filters, charts, progress bars, alerts, confirmation pages, CSV upload, and PDF upload. Chart labels, placeholders, status badges, and validation messages use the same text and muted-text tokens so they remain readable in both themes.

The toggle is a keyboard-focusable button with translated accessible labels. The layout remains usable on smaller screens, including the login cards and the top-bar controls. English and Turkish both include the theme labels.

## 27. PostgreSQL Materialized Views and Refresh Mechanisms

On PostgreSQL, migration `0005_course_po_materialized_view` creates `course_po_report_mv` and a unique index on `(course_id, program_outcome_id)`. The view stores, for each course and program outcome, the number of students with a score and the average PO score.

The current demonstration dataset contains 34 materialized-view rows.

The view computes weighted LO scores from grades and Assessment–LO weights, then weighted course PO scores from LO–PO weights.

Refresh behavior:

- Django `post_save` and `post_delete` signals refresh the view after commits that change students, courses, enrollments, grades, assessments, outcomes, or mappings.
- Refresh is scheduled with `transaction.on_commit()`, so it runs only after a successful commit.
- CSV grade import suppresses those per-row refreshes, then schedules exactly one refresh after a successful commit. A successful 50-row CSV import refreshes the view once. A failed import does not refresh the view.
- SQLite skips view creation and uses the Python report path.
- Raw SQL changes and some other bulk operations still do not trigger Django model signals. After those operations, refresh the view manually:

```sql
REFRESH MATERIALIZED VIEW course_po_report_mv;
```

`seed_second_instructor_demo` refreshes the view after it finishes.

See [MATERIALIZED_VIEW.md](MATERIALIZED_VIEW.md) for the view design, refresh behavior, and documented local benchmark notes.

## 28. Database Indexes, Table Measurements, and Performance Benchmarks

### Indexes

| Index | Object | Columns |
| --- | --- | --- |
| `po_lo_lookup_idx` | `LearningOutcomeProgramOutcome` | `(program_outcome, learning_outcome)` |
| `course_po_report_mv_idx` | `course_po_report_mv` | unique `(course_id, program_outcome_id)` |

The models also define unique constraints for course learning outcomes, enrollments, grades, and mappings.

### Current PostgreSQL table measurements

The measurements below were taken from local PostgreSQL database `student_outcome_db` on the current six-course demonstration dataset. Row counts are `COUNT(*)` results. Table size is `pg_relation_size`. Total relation size is `pg_total_relation_size` and includes indexes. These size figures describe the local database at measurement time. The hosted Render database was verified to have the same academic row counts; table-size bytes were not remeasured on Render.

| Table | Rows | Columns | Table size | Total relation size |
| --- | ---: | ---: | ---: | ---: |
| `students_student` | 20 | 6 | 8192 bytes | 106496 bytes |
| `students_course` | 6 | 4 | 8192 bytes | 57344 bytes |
| `students_course_instructors` | 6 | 3 | 8192 bytes | 73728 bytes |
| `students_enrollment` | 120 | 3 | 8192 bytes | 73728 bytes |
| `students_assessment` | 18 | 4 | 8192 bytes | 40960 bytes |
| `students_grade` | 360 | 4 | 32768 bytes | 172032 bytes |
| `students_learningoutcome` | 24 | 4 | 8192 bytes | 65536 bytes |
| `students_programoutcome` | 11 | 3 | 8192 bytes | 49152 bytes |
| `students_assessmentlearningoutcome` | 54 | 4 | 8192 bytes | 73728 bytes |
| `students_learningoutcomeprogramoutcome` | 48 | 4 | 8192 bytes | 90112 bytes |
| `course_po_report_mv` | 34 | 4 | 8192 bytes | 40960 bytes |
| `auth_user` | 6 | 11 | 8192 bytes | 65536 bytes |

`students_course` stores course fields only. Instructor assignment is stored in `students_course_instructors`. Most academic tables are still small enough to fit in one or a few PostgreSQL pages, so total relation size is dominated by indexes and relation overhead rather than row payload.

### Materialized view benchmark

The results below were measured locally against PostgreSQL database `student_outcome_db` with `benchmark_materialized_view.py --course CSE311`. The script accepts `CSE311` and resolves it to the stored course code `CSE 311`.

```bash
DB_ENGINE=postgresql DB_NAME=student_outcome_db DB_USER=your_postgresql_username python benchmark_materialized_view.py --course CSE311
```

#### Previously verified four-course measurement

These figures were recorded when the local demonstration dataset still used the earlier mapping volume. They are preserved with their original context.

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

Result consistency: the Python calculation and the materialized view returned identical rows for CSE 311. No rounding differences were observed in that run.

```text
Old result: [(3, 20, 74.01), (4, 20, 70.34), (5, 20, 68.72), (6, 20, 74.01), (8, 20, 74.2), (9, 20, 74.2), (12, 20, 66.7)]
New result: [(3, 20, 74.01), (4, 20, 70.34), (5, 20, 68.72), (6, 20, 74.01), (8, 20, 74.2), (9, 20, 74.2), (12, 20, 66.7)]
```

Each tuple is `(program_outcome_id, student_count, average_score)`.

#### Current six-course measurement

The same CSE 311 benchmark was rerun after the demonstration dataset expanded to six courses. CSE 311 still has 20 enrolled students and the same seven mapped program outcomes.

| Metric | Original Python method | Materialized view |
| --- | ---: | ---: |
| Average execution time | 243.2276 ms | 0.2046 ms |
| SQL queries | 1402 | 2 |
| Speedup | — | 1188.73x |
| Time reduction | — | 99.92% |

The Python calculation and the materialized view again returned identical CSE 311 rows:

```text
Old result: [(3, 20, 74.01), (4, 20, 70.34), (5, 20, 68.72), (6, 20, 74.01), (8, 20, 74.2), (9, 20, 74.2), (12, 20, 66.7)]
New result: [(3, 20, 74.01), (4, 20, 70.34), (5, 20, 68.72), (6, 20, 74.01), (8, 20, 74.2), (9, 20, 74.2), (12, 20, 66.7)]
```

The small change in Python timing between the two local runs is ordinary measurement variation. It is not evidence of a new optimization.

Limitations of these measurements:

- The figures describe local runs on the 20-student CSE 311 demonstration course.
- The Python method issues many per-enrollment queries, so its query count grows with enrollment and mapping volume.
- Refresh time is not included. A full materialized-view refresh can add write overhead and temporarily block report reads.
- PostgreSQL and Python rounding may differ by 0.01 in edge cases, even though these CSE 311 runs matched.
- [MATERIALIZED_VIEW.md](MATERIALIZED_VIEW.md) still records an earlier historical benchmark on a one-student `TEST321` course. Those older figures are not the current measured results.

### PostgreSQL index benchmark

`benchmark_postgresql_indexes.py` is a read-only comparison of `po_lo_lookup_idx`. It uses transaction-local planner settings, `EXPLAIN (ANALYZE, BUFFERS)`, and median execution times. It does not drop indexes or change records. The script takes no command-line arguments.

```bash
DB_ENGINE=postgresql DB_NAME=student_outcome_db DB_USER=your_postgresql_username python benchmark_postgresql_indexes.py
```

#### Previously verified 32-mapping measurement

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

PostgreSQL did not use `po_lo_lookup_idx` when index scans were enabled. The 32-row mapping table was too small to demonstrate a measurable improvement from the index. Planner settings were applied with `SET LOCAL` inside a transaction and were not changed permanently.

#### Current 48-mapping measurement

The index benchmark was rerun on the current demonstration dataset.

Measured dataset:

- Database: PostgreSQL `student_outcome_db`
- Index: `po_lo_lookup_idx`
- LO–PO mappings: 48
- Table size: 8192 bytes
- Selected program outcome: PO2 (`id=4`)
- Matching mappings: 12
- Measurements: 5 rounds × 200 executions after 20 warm-up runs

| Planner mode | Scan type | `po_lo_lookup_idx` used | Median execution time |
| --- | --- | --- | ---: |
| Index scans enabled | Seq Scan | No | 0.0469 ms |
| Index scans disabled | Seq Scan | No | 0.0475 ms |

Percentage difference, disabled versus enabled: `1.23%`.

Query plan with index scans enabled:

```text
Sort  (cost=1.02..1.03 rows=1 width=10) (actual time=0.038..0.039 rows=12 loops=1)
  Sort Key: learning_outcome_id
  Sort Method: quicksort  Memory: 25kB
  Buffers: shared hit=4
  ->  Seq Scan on students_learningoutcomeprogramoutcome  (cost=0.00..1.01 rows=1 width=10) (actual time=0.011..0.018 rows=12 loops=1)
        Filter: (program_outcome_id = 4)
        Rows Removed by Filter: 36
        Buffers: shared hit=1
Planning:
  Buffers: shared hit=5
Planning Time: 0.083 ms
Execution Time: 0.054 ms
```

Query plan with index scans disabled:

```text
Sort  (cost=1.02..1.03 rows=1 width=10) (actual time=0.003..0.004 rows=12 loops=1)
  Sort Key: learning_outcome_id
  Sort Method: quicksort  Memory: 25kB
  Buffers: shared hit=1
  ->  Seq Scan on students_learningoutcomeprogramoutcome  (cost=0.00..1.01 rows=1 width=10) (actual time=0.001..0.002 rows=12 loops=1)
        Filter: (program_outcome_id = 4)
        Rows Removed by Filter: 36
        Buffers: shared hit=1
Planning Time: 0.010 ms
Execution Time: 0.006 ms
```

Round medians with index scans enabled: `0.1065, 0.0489, 0.0450, 0.0427, 0.0440` ms.
Round medians with index scans disabled: `0.0444, 0.0450, 0.0444, 0.0815, 0.0901` ms.

PostgreSQL still did not use `po_lo_lookup_idx` when index scans were enabled. The current 48-row mapping table remains too small to demonstrate a measurable improvement from the index. The index exists and is available to the planner, but these measurements do not show that PostgreSQL chose it.

`benchmark_indexes.py` is a separate SQLite script that forces indexed and unindexed lookups. It is not part of the automated test suite.

## 29. Transactions and Isolation

- PostgreSQL connections use `READ COMMITTED` isolation.
- CSV grade import saves all valid rows in `transaction.atomic()`. Invalid files save nothing. A write failure during import rolls back every grade change from that file.
- PDF program outcome import creates outcomes in `transaction.atomic()`. Validation errors roll back the file's changes.
- Grade editing uses `transaction.atomic()` and `select_for_update()`. If validation fails, the previous score remains.
- Enrollment edits cannot change the student or course while grades exist for that enrollment.
- Materialized-view refresh is registered with `transaction.on_commit()`, so a rolled-back write does not refresh the view. CSV import refreshes the view once after a successful commit.
- `generate_data` runs inside a single atomic transaction.
- `seed_second_instructor_demo` creates or reuses the second-instructor demonstration records inside a single atomic transaction, then refreshes the materialized view.

The project does not implement table partitioning, replication, or additional fault-tolerance mechanisms.

## 30. Automated Testing

Run the full suite with:

```bash
python manage.py test
```

To run the suite against PostgreSQL:

```bash
DB_ENGINE=postgresql DB_NAME=student_outcome_db DB_USER=your_postgresql_username python manage.py test
```

Django creates a separate test database. The PostgreSQL materialized-view tests run only when the test database is PostgreSQL.

The latest locally verified PostgreSQL test run passed all 198 tests in 35.530 seconds.

The suite covers:

- authentication and role existence;
- role-based login, role mismatch rejection, secondary Admin and Viewer login, and translated login pages;
- role-based access and data isolation;
- instructor course isolation, including direct URL access and CSV assessment checks;
- LO and PO calculation;
- weighted course averages, grouped course grades, missing grades, class average rows, and grade-page filters;
- student versus class average calculation, charts, missing grades, provisional labels, and role access;
- combined PO calculation, missing grades, zero scores, and combined-profile permissions;
- student dashboard PO chart behavior;
- department dashboard aggregation, permissions, and course comparison;
- CSV import success, NaN and non-finite rejection, malformed-file handling, oversized fields, and transaction rollback;
- invalid report query identifiers returning HTTP 404;
- enrollment reassignment protection while grades exist;
- PDF import creation, duplicate handling, missing descriptions, OBS numbered lists, and access control;
- transactional grade editing;
- English and Turkish page rendering, including dashboard **View Students** and **LO-PO Mapping** translations;
- Light Mode and Dark Mode markup, default theme, translated toggle labels, and dark palette variables;
- PostgreSQL materialized-view report results and a single refresh after a successful 50-row CSV import.

## 31. GitHub Actions CI/CD

GitHub Actions and Render have different jobs. GitHub Actions tests the code and can package a zip artifact. Render builds and hosts the live site.

### Continuous integration

`.github/workflows/ci.yml` runs on pushes and pull requests targeting `main`.

The job:

1. Starts a PostgreSQL 17 service with database `student_outcome_db`.
2. Checks out the repository.
3. Sets up Python 3.13.
4. Installs `requirements.txt`.
5. Runs `python manage.py test` with `DJANGO_SECRET_KEY` from GitHub secrets and PostgreSQL connection variables, including `DB_ENGINE=postgresql`.

CI therefore tests against PostgreSQL, including materialized-view behavior.

### Artifact packaging

`.github/workflows/cd.yml` runs on pushes to `main` and can also be started manually.

The job:

1. Checks out the repository.
2. Sets up Python 3.13.
3. Installs dependencies.
4. Runs `python manage.py test`. The CD workflow does not start PostgreSQL and does not set `DB_ENGINE=postgresql`, so those tests use the SQLite fallback.
5. Creates `deployment/student-outcome-system.zip` with `git archive`.
6. Uploads that zip as the `student-outcome-system` artifact, retained for 7 days.

This workflow packages the repository. It does not deploy the application to Render or to any other live server. A successful packaging run is not the production deployment.

### Render automatic deployment

The live site at [https://student-outcome-system.onrender.com](https://student-outcome-system.onrender.com) is deployed by Render from the GitHub `main` branch. Render runs `build.sh`, starts Gunicorn, and connects to the hosted PostgreSQL database. That Render deploy is independent of the GitHub Actions zip artifact.

## 32. Project Structure

```text
StudentOutcomeSystem/
├── .github/workflows/
│   ├── ci.yml
│   └── cd.yml
├── build.sh
├── render.yaml
├── config/
│   ├── settings.py
│   ├── urls.py
│   ├── wsgi.py
│   └── asgi.py
├── locale/tr/LC_MESSAGES/
│   ├── django.po
│   └── django.mo
├── students/
│   ├── management/commands/
│   │   ├── generate_data.py
│   │   └── seed_second_instructor_demo.py
│   ├── migrations/
│   ├── static/students/
│   │   ├── app.css
│   │   └── login.css
│   ├── templates/
│   │   ├── registration/login.html
│   │   └── students/
│   │       ├── base.html
│   │       └── includes/
│   │           ├── language_switcher.html
│   │           ├── theme_boot.html
│   │           ├── theme_script.html
│   │           └── theme_toggle.html
│   ├── admin.py
│   ├── context_processors.py
│   ├── csv_import.py
│   ├── forms.py
│   ├── middleware.py
│   ├── models.py
│   ├── pdf_import.py
│   ├── permissions.py
│   ├── services.py
│   ├── signals.py
│   ├── urls.py
│   ├── views.py
│   ├── tests.py
│   ├── test_authentication.py
│   ├── test_combined_po_profile.py
│   ├── test_course_reassignment.py
│   ├── test_csv_import.py
│   ├── test_department_performance.py
│   ├── test_grade_transaction.py
│   ├── test_grouped_course_grades.py
│   ├── test_i18n.py
│   ├── test_instructor_course_isolation.py
│   ├── test_materialized_view.py
│   ├── test_pdf_import.py
│   ├── test_query_parameters.py
│   ├── test_role_login.py
│   ├── test_role_permissions.py
│   ├── test_student_class_average.py
│   ├── test_student_dashboard.py
│   └── test_theme.py
├── benchmark_indexes.py
├── benchmark_materialized_view.py
├── benchmark_postgresql_indexes.py
├── MATERIALIZED_VIEW.md
├── POSTGRESQL_SETUP.md
├── manage.py
├── requirements.txt
└── sample_grades.csv
```

`db.sqlite3`, `.env`, local database backups, and the local virtual environment are local files and are not required to be committed.

## 33. Known Limitations and Future Improvements

Known limitations:

- SQLite does not create or refresh `course_po_report_mv`. Course reports and department course comparison then use Python calculations.
- Materialized-view refresh happens after Django model save and delete signals, and once after a successful CSV import. Raw SQL and some other bulk operations still need a manual refresh.
- Full materialized-view refresh can add write overhead and temporarily block report reads.
- PostgreSQL and Python rounding may differ by 0.01 in edge cases.
- Invalid cross-course assessment mappings are handled differently by the SQL view and the Python services.
- PDF import requires extractable text. Numbered OBS lists are accepted only when a recognized OBS heading is present. OCR is not implemented.
- Instructor assignment is managed in Django admin, not on the course form.
- User accounts and role groups are managed in Django admin. SOS has no custom user-management pages.
- The cancelled Department Head management enhancement is not part of the application. Department Head accounts cannot create student or instructor accounts, courses, or enrollments from SOS pages.
- GitHub Actions CD packages an artifact and does not deploy the live site. Render deploys `main` separately.
- The hosted site runs on Render free plans. The web service can spin down after idle time, the filesystem is ephemeral, and the free PostgreSQL database expires after 30 days unless it is upgraded.
- Render documents free instances as unsuitable for production applications. This deployment is a demonstration host.
- The current PostgreSQL index benchmark used 48 LO–PO mappings, and PostgreSQL did not use `po_lo_lookup_idx` on that dataset.
- The current materialized-view benchmark measured CSE 311 with 20 enrolled students. Results can differ on other courses or larger datasets.
- The demonstration dataset is small. Table-size and timing figures describe that local dataset only.
- `MATERIALIZED_VIEW.md` still contains an earlier historical one-student benchmark and is not the current measured result set.
- Demonstration courses, students, mappings, and grades are illustrative project data, not official university curriculum or official academic records.
- `seed_second_instructor_demo` requires the original demonstration instructor, students, and program outcomes to already exist.
- Theme preference is stored in the browser. Clearing site data returns the interface to Light Mode.
- Partitioning, replication, and fault-tolerance mechanisms are not implemented.

Possible future improvements, none of which are currently implemented:

- Measure index and materialized-view performance on a larger dataset.
- Refresh the materialized view after raw SQL or other bulk writes that still bypass model signals.
- Align CD tests with the PostgreSQL configuration used by CI.
- Add OCR only if scanned PDF import becomes a requirement.
- Move the hosted demonstration off Render free plans if a longer-lived production service is required.
