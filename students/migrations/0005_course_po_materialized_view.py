from django.db import migrations


def create_materialized_view(apps, schema_editor):
    if schema_editor.connection.vendor != "postgresql":
        return

    schema_editor.execute("""
        CREATE MATERIALIZED VIEW course_po_report_mv AS

        WITH lo_scores AS (
            SELECT
                e.id AS enrollment_id,
                e.course_id,
                lo.id AS lo_id,
                ROUND(
                    (
                        SUM(g.score * alo.weight) /
                        NULLIF(SUM(alo.weight), 0)
                    )::numeric, 2
                ) AS lo_score

            FROM students_enrollment e

            JOIN students_learningoutcome lo
                ON lo.course_id = e.course_id

            JOIN students_assessmentlearningoutcome alo
                ON alo.learning_outcome_id = lo.id

            JOIN students_assessment a
                ON a.id = alo.assessment_id
                AND a.course_id = e.course_id

            JOIN students_grade g
                ON g.enrollment_id = e.id
                AND g.assessment_id = a.id

            GROUP BY e.id, e.course_id, lo.id
        ),

        po_scores AS (
            SELECT
                ls.enrollment_id,
                ls.course_id,
                lp.program_outcome_id,

                ROUND(
                    SUM(ls.lo_score * lp.weight) /
                    NULLIF(SUM(lp.weight), 0), 2
                ) AS po_score

            FROM lo_scores ls

            JOIN students_learningoutcomeprogramoutcome lp
                ON lp.learning_outcome_id = ls.lo_id

            WHERE ls.lo_score IS NOT NULL

            GROUP BY
                ls.enrollment_id,
                ls.course_id,
                lp.program_outcome_id
        )

        SELECT
            lo.course_id,
            lp.program_outcome_id,
            COUNT(ps.po_score) AS student_count,
            ROUND(AVG(ps.po_score), 2) AS average_score

        FROM students_learningoutcome lo

        JOIN students_learningoutcomeprogramoutcome lp
            ON lp.learning_outcome_id = lo.id

        LEFT JOIN po_scores ps
            ON ps.course_id = lo.course_id
            AND ps.program_outcome_id = lp.program_outcome_id

        WHERE lo.id = (
            SELECT MIN(lo2.id)
            FROM students_learningoutcome lo2
            JOIN students_learningoutcomeprogramoutcome lp2
                ON lp2.learning_outcome_id = lo2.id
            WHERE lo2.course_id = lo.course_id
                AND lp2.program_outcome_id = lp.program_outcome_id
        )

        GROUP BY lo.course_id, lp.program_outcome_id;
    """)

    schema_editor.execute("""
        CREATE UNIQUE INDEX course_po_report_mv_idx
        ON course_po_report_mv
        (course_id, program_outcome_id);
    """)


def drop_materialized_view(apps, schema_editor):
    if schema_editor.connection.vendor == "postgresql":
        schema_editor.execute("""
            DROP MATERIALIZED VIEW IF EXISTS course_po_report_mv;
        """)


class Migration(migrations.Migration):

    dependencies = [
        ("students", "0004_assessment_weight"),
    ]

    operations = [
        migrations.RunPython(
            create_materialized_view,
            drop_materialized_view,
        ),
    ]
