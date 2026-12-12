# PostgreSQL Setup

## Install dependencies

pip install -r requirements.txt

## Database configuration

Create a PostgreSQL database named student_outcome_db.

Set the following environment variables:

- DB_ENGINE=postgresql
- DB_NAME=student_outcome_db
- DB_USER=your_postgresql_username
- DB_PASSWORD=your_postgresql_password
- DB_HOST=localhost
- DB_PORT=5432

## Run migrations

python manage.py migrate

## Start the application

python manage.py runserver

## SQLite fallback

If DB_ENGINE is not set to postgresql,
the application continues to use SQLite.
