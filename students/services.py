
from django.db import connection
from django.db.models import Count

from .models import (
    Assessment,
    Course,
    Enrollment,
    LearningOutcome,
    ProgramOutcome,
    Grade,
    AssessmentLearningOutcome,
    LearningOutcomeProgramOutcome,
    Student,
)

WEIGHT_TOTAL_TOLERANCE = 0.01


def calculate_lo_score(enrollment_id, lo_id):
    """
    Calculate a student's Learning Outcome score.
    Example: 90 * 0.6 + 80 * 0.4 = 86
    """
    enrollment = Enrollment.objects.get(id=enrollment_id)
    lo = LearningOutcome.objects.get(id=lo_id)

    if enrollment.course_id != lo.course_id:
        raise ValueError("Learning outcome belongs to another course.")

    mappings = AssessmentLearningOutcome.objects.filter(
        learning_outcome=lo
    ).select_related("assessment")

    weighted_sum = 0
    total_weight = 0

    for mapping in mappings:
        if mapping.assessment.course_id != enrollment.course_id:
            raise ValueError("Assessment belongs to another course.")

        grade = Grade.objects.filter(
            enrollment=enrollment,
            assessment=mapping.assessment
        ).first()

        if grade is not None:
            weighted_sum += grade.score * mapping.weight
            total_weight += mapping.weight

    if total_weight == 0:
        return None

    return round(weighted_sum / total_weight, 2)


def calculate_po_score(enrollment_id, po_id):
    """
    Calculate a student's Program Outcome score
    from the Learning Outcomes of one enrolled course.
    """
    enrollment = Enrollment.objects.get(id=enrollment_id)
    po = ProgramOutcome.objects.get(id=po_id)

    mappings = LearningOutcomeProgramOutcome.objects.filter(
        program_outcome=po,
        learning_outcome__course=enrollment.course
    ).select_related("learning_outcome")

    weighted_sum = 0
    total_weight = 0

    for mapping in mappings:
        lo_score = calculate_lo_score(
            enrollment.id,
            mapping.learning_outcome_id
        )

        if lo_score is not None:
            weighted_sum += lo_score * mapping.weight
            total_weight += mapping.weight

    if total_weight == 0:
        return None

    return round(weighted_sum / total_weight, 2)


def _weighted_lo_score(assessment_mappings, grade_lookup, enrollment):
    """
    Compute one enrollment's LO score from prefetched mappings and grades.
    Missing grades are excluded. A recorded score of zero is kept.
    """
    weighted_sum = 0
    total_weight = 0

    for mapping in assessment_mappings:
        if mapping.assessment.course_id != enrollment.course_id:
            raise ValueError("Assessment belongs to another course.")

        grade_score = grade_lookup.get(
            (enrollment.id, mapping.assessment_id)
        )

        if grade_score is not None:
            weighted_sum += grade_score * mapping.weight
            total_weight += mapping.weight

    if total_weight == 0:
        return None

    return round(weighted_sum / total_weight, 2)


def _load_student_lo_scores(student):
    """
    Load enrollments and measured LO scores for a student with a
    bounded number of queries.
    """
    enrollments = list(
        Enrollment.objects.filter(student=student).select_related("course")
    )

    if not enrollments:
        return enrollments, {}

    enrollment_by_course = {
        enrollment.course_id: enrollment
        for enrollment in enrollments
    }
    course_ids = list(enrollment_by_course.keys())
    enrollment_ids = [enrollment.id for enrollment in enrollments]

    assessment_mappings = AssessmentLearningOutcome.objects.filter(
        learning_outcome__course_id__in=course_ids
    ).select_related("assessment", "learning_outcome")

    mappings_by_lo = {}
    for mapping in assessment_mappings:
        mappings_by_lo.setdefault(
            mapping.learning_outcome_id, []
        ).append(mapping)

    grade_lookup = {
        (enrollment_id, assessment_id): score
        for enrollment_id, assessment_id, score in Grade.objects.filter(
            enrollment_id__in=enrollment_ids
        ).values_list("enrollment_id", "assessment_id", "score")
    }

    lo_scores = {}

    for lo_id, mappings in mappings_by_lo.items():
        course_id = mappings[0].learning_outcome.course_id
        enrollment = enrollment_by_course.get(course_id)

        if enrollment is None:
            continue

        lo_scores[(enrollment.id, lo_id)] = _weighted_lo_score(
            mappings,
            grade_lookup,
            enrollment
        )

    return enrollments, lo_scores


def _combined_po_result(po, enrollments, lo_scores, lo_po_mappings):
    """
    Combine measured LO scores for one program outcome.

    Each measured LO contributes with its LO–PO mapping weight.
    Missing LO scores are omitted from both the numerator and
    the denominator. A measured score of zero is included.
    """
    enrollment_by_course = {
        enrollment.course_id: enrollment
        for enrollment in enrollments
    }

    weighted_sum = 0
    total_weight = 0
    contributing_course_ids = set()

    for mapping in lo_po_mappings:
        if mapping.program_outcome_id != po.id:
            continue

        enrollment = enrollment_by_course.get(
            mapping.learning_outcome.course_id
        )

        if enrollment is None:
            continue

        lo_score = lo_scores.get(
            (enrollment.id, mapping.learning_outcome_id)
        )

        if lo_score is not None:
            weighted_sum += lo_score * mapping.weight
            total_weight += mapping.weight
            contributing_course_ids.add(enrollment.course_id)

    if total_weight == 0:
        return {
            "outcome": po,
            "score": None,
            "contributing_course_count": 0,
        }

    return {
        "outcome": po,
        "score": round(weighted_sum / total_weight, 2),
        "contributing_course_count": len(contributing_course_ids),
    }


def calculate_combined_po_score(student_id, po_id):
    """
    Calculate a student's overall Program Outcome score across
    every enrolled course.

    The score is the weighted average of all measured Learning
    Outcome scores and their LO–PO mapping weights. Missing
    scores are excluded. Valid zero scores are preserved.
    Returns None when there is no measured contribution.
    """
    student = Student.objects.get(id=student_id)
    po = ProgramOutcome.objects.get(id=po_id)

    enrollments, lo_scores = _load_student_lo_scores(student)

    if not enrollments:
        return None

    lo_po_mappings = LearningOutcomeProgramOutcome.objects.filter(
        program_outcome=po,
        learning_outcome__course_id__in=[
            enrollment.course_id for enrollment in enrollments
        ]
    ).select_related("learning_outcome")

    result = _combined_po_result(
        po,
        enrollments,
        lo_scores,
        lo_po_mappings
    )

    return result["score"]


def get_combined_po_profile(student):
    """
    Return combined scores for every configured Program Outcome.
    """
    program_outcomes = list(
        ProgramOutcome.objects.all().order_by("code")
    )
    enrollments, lo_scores = _load_student_lo_scores(student)

    if enrollments:
        lo_po_mappings = list(
            LearningOutcomeProgramOutcome.objects.filter(
                learning_outcome__course_id__in=[
                    enrollment.course_id for enrollment in enrollments
                ]
            ).select_related("learning_outcome", "program_outcome")
        )
    else:
        lo_po_mappings = []

    return [
        _combined_po_result(
            po,
            enrollments,
            lo_scores,
            lo_po_mappings
        )
        for po in program_outcomes
    ]


def _average_measured_scores(scores):
    """
    Equal-weight average of measured scores.

    Missing values are excluded. A recorded score of zero is kept.
    Returns (average, contributing_count). The average is None
    when no measured score is available.
    """
    measured = [score for score in scores if score is not None]

    if not measured:
        return None, 0

    return round(sum(measured) / len(measured), 2), len(measured)


def _load_department_lo_scores():
    """
    Load every enrollment and measured LO score with a bounded
    number of queries, using the same weighting rules as the
    combined student PO profile.
    """
    students = list(Student.objects.all().order_by("id"))
    enrollments = list(
        Enrollment.objects.select_related("course", "student")
    )

    enrollments_by_student = {}
    enrollments_by_course = {}

    for enrollment in enrollments:
        enrollments_by_student.setdefault(
            enrollment.student_id, []
        ).append(enrollment)
        enrollments_by_course.setdefault(
            enrollment.course_id, []
        ).append(enrollment)

    if not enrollments:
        return students, enrollments_by_student, enrollments_by_course, {}

    course_ids = list(enrollments_by_course.keys())
    enrollment_ids = [enrollment.id for enrollment in enrollments]

    assessment_mappings = AssessmentLearningOutcome.objects.filter(
        learning_outcome__course_id__in=course_ids
    ).select_related("assessment", "learning_outcome")

    mappings_by_lo = {}
    for mapping in assessment_mappings:
        mappings_by_lo.setdefault(
            mapping.learning_outcome_id, []
        ).append(mapping)

    grade_lookup = {
        (enrollment_id, assessment_id): score
        for enrollment_id, assessment_id, score in Grade.objects.filter(
            enrollment_id__in=enrollment_ids
        ).values_list("enrollment_id", "assessment_id", "score")
    }

    lo_scores = {}

    for lo_id, mappings in mappings_by_lo.items():
        course_id = mappings[0].learning_outcome.course_id

        for enrollment in enrollments_by_course.get(course_id, []):
            lo_scores[(enrollment.id, lo_id)] = _weighted_lo_score(
                mappings,
                grade_lookup,
                enrollment
            )

    return (
        students,
        enrollments_by_student,
        enrollments_by_course,
        lo_scores,
    )


def _course_po_score(enrollment, po, lo_scores, lo_po_mappings):
    """
    Calculate one enrollment's course-level PO score with the
    same weighted LO contribution rules as calculate_po_score.
    """
    weighted_sum = 0
    total_weight = 0

    for mapping in lo_po_mappings:
        if mapping.program_outcome_id != po.id:
            continue

        if mapping.learning_outcome.course_id != enrollment.course_id:
            continue

        lo_score = lo_scores.get(
            (enrollment.id, mapping.learning_outcome_id)
        )

        if lo_score is not None:
            weighted_sum += lo_score * mapping.weight
            total_weight += mapping.weight

    if total_weight == 0:
        return None

    return round(weighted_sum / total_weight, 2)


def _course_comparison_from_materialized_view(courses, program_outcomes):
    outcomes_by_id = {po.id: po for po in program_outcomes}
    rows_by_course = {course.id: [] for course in courses}

    with connection.cursor() as cursor:
        cursor.execute("""
            SELECT
                course_id,
                program_outcome_id,
                student_count,
                average_score
            FROM course_po_report_mv
            ORDER BY course_id, program_outcome_id
        """)
        rows = cursor.fetchall()

    for course_id, po_id, student_count, average_score in rows:
        if course_id not in rows_by_course or po_id not in outcomes_by_id:
            continue

        score = (
            float(average_score)
            if average_score is not None
            else None
        )
        rows_by_course[course_id].append({
            "outcome": outcomes_by_id[po_id],
            "student_count": student_count,
            "average_score": score,
        })

    comparison = []

    for course in courses:
        po_rows = rows_by_course.get(course.id, [])
        measured_averages = [
            row["average_score"]
            for row in po_rows
            if row["average_score"] is not None
        ]
        course_average, measured_po_count = _average_measured_scores(
            measured_averages
        )

        comparison.append({
            "course": course,
            "enrollment_count": course.enrollment_count,
            "po_results": po_rows,
            "measured_po_count": measured_po_count,
            "average_score": course_average,
        })

    return comparison


def _course_comparison_from_scores(
    courses,
    program_outcomes,
    enrollments_by_course,
    lo_scores,
    lo_po_mappings,
):
    comparison = []

    mapped_po_ids_by_course = {}
    for mapping in lo_po_mappings:
        mapped_po_ids_by_course.setdefault(
            mapping.learning_outcome.course_id, set()
        ).add(mapping.program_outcome_id)

    outcomes_by_id = {po.id: po for po in program_outcomes}

    for course in courses:
        po_rows = []
        mapped_ids = mapped_po_ids_by_course.get(course.id, set())

        for po_id in sorted(
            mapped_ids,
            key=lambda item: outcomes_by_id[item].code
            if item in outcomes_by_id else item
        ):
            po = outcomes_by_id.get(po_id)
            if po is None:
                continue

            scores = []
            for enrollment in enrollments_by_course.get(course.id, []):
                score = _course_po_score(
                    enrollment,
                    po,
                    lo_scores,
                    lo_po_mappings
                )
                if score is not None:
                    scores.append(score)

            average_score, student_count = _average_measured_scores(scores)
            po_rows.append({
                "outcome": po,
                "student_count": student_count,
                "average_score": average_score,
            })

        measured_averages = [
            row["average_score"]
            for row in po_rows
            if row["average_score"] is not None
        ]
        course_average, measured_po_count = _average_measured_scores(
            measured_averages
        )

        comparison.append({
            "course": course,
            "enrollment_count": course.enrollment_count,
            "po_results": po_rows,
            "measured_po_count": measured_po_count,
            "average_score": course_average,
        })

    return comparison


def get_department_performance_dashboard():
    """
    Build department-wide Program Outcome performance.

    Each student's combined PO score is calculated with the existing
    combined profile rules. Department-wide PO averages then give
    every measured student equal weight. Missing scores are omitted
    and valid zero scores are included. The overall department
    average is the equal-weight mean of the measured department-wide
    PO averages.
    """
    program_outcomes = list(
        ProgramOutcome.objects.all().order_by("code")
    )
    courses = list(
        Course.objects.annotate(
            enrollment_count=Count("enrollment")
        ).order_by("course_code")
    )

    (
        students,
        enrollments_by_student,
        enrollments_by_course,
        lo_scores,
    ) = _load_department_lo_scores()

    lo_po_mappings = list(
        LearningOutcomeProgramOutcome.objects.select_related(
            "learning_outcome",
            "program_outcome"
        )
    )

    scores_by_po = {po.id: [] for po in program_outcomes}
    students_with_measured_results = 0

    for student in students:
        student_enrollments = enrollments_by_student.get(student.id, [])
        student_has_measured_score = False

        for po in program_outcomes:
            result = _combined_po_result(
                po,
                student_enrollments,
                lo_scores,
                lo_po_mappings
            )
            scores_by_po[po.id].append(result["score"])

            if result["score"] is not None:
                student_has_measured_score = True

        if student_has_measured_score:
            students_with_measured_results += 1

    po_results = []

    for po in program_outcomes:
        average_score, contributing_students = _average_measured_scores(
            scores_by_po[po.id]
        )
        po_results.append({
            "outcome": po,
            "average_score": average_score,
            "contributing_students": contributing_students,
        })

    measured_po_averages = [
        result["average_score"]
        for result in po_results
        if result["average_score"] is not None
    ]
    overall_average, measured_po_count = _average_measured_scores(
        measured_po_averages
    )

    measured_results = [
        result for result in po_results
        if result["average_score"] is not None
    ]
    highest_outcomes = []
    lowest_outcomes = []

    if measured_results:
        highest_score = max(
            result["average_score"] for result in measured_results
        )
        lowest_score = min(
            result["average_score"] for result in measured_results
        )
        highest_outcomes = [
            result for result in measured_results
            if result["average_score"] == highest_score
        ]
        lowest_outcomes = [
            result for result in measured_results
            if result["average_score"] == lowest_score
        ]

    if connection.vendor == "postgresql":
        course_comparison = _course_comparison_from_materialized_view(
            courses,
            program_outcomes
        )
    else:
        course_comparison = _course_comparison_from_scores(
            courses,
            program_outcomes,
            enrollments_by_course,
            lo_scores,
            lo_po_mappings
        )

    return {
        "student_count": len(students),
        "course_count": len(courses),
        "po_count": len(program_outcomes),
        "students_with_measured_results": students_with_measured_results,
        "overall_average": overall_average,
        "measured_po_count": measured_po_count,
        "po_results": po_results,
        "highest_outcomes": highest_outcomes,
        "lowest_outcomes": lowest_outcomes,
        "course_comparison": course_comparison,
        "has_measured_results": bool(measured_results),
    }


def _assessment_weights_complete(assessments):
    if not assessments:
        return False

    total_weight = sum(assessment.weight or 0 for assessment in assessments)
    return abs(total_weight - 100) <= WEIGHT_TOTAL_TOLERANCE


def _comparison_status(difference):
    if difference is None:
        return None
    if difference > 0:
        return "above"
    if difference < 0:
        return "below"
    return "equal"


def _score_difference(student_score, class_average):
    if student_score is None or class_average is None:
        return None
    return round(student_score - class_average, 2)


def calculate_weighted_course_average(assessments, scores_by_assessment_id):
    """
    Weighted course average from Assessment.weight.

    Missing grades are excluded from both the numerator and the
    denominator. A recorded score of zero is included. Assessments
    with a weight of zero are displayed separately and do not
    contribute to the weighted average.

    Returns (average, measured_weight, measured_assessment_count).
    The average is None when no positively weighted measured
    assessment is available.
    """
    weighted_sum = 0.0
    total_weight = 0.0
    measured_count = 0

    for assessment in assessments:
        score = scores_by_assessment_id.get(assessment.id)
        if score is None:
            continue

        measured_count += 1
        weight = assessment.weight or 0
        if weight > 0:
            weighted_sum += score * weight
            total_weight += weight

    if total_weight == 0:
        return None, 0.0, measured_count

    return round(weighted_sum / total_weight, 2), total_weight, measured_count


def get_student_class_average_report(student, course):
    """
    Compare one student's grades with aggregated class averages
    for a single enrolled course.

    Class assessment averages use recorded scores only. The class
    course average is the equal-weight mean of enrolled students'
    weighted course averages. Other students' identities and
    individual grades are never included in the returned report.
    """
    enrollment = Enrollment.objects.filter(
        student=student,
        course=course
    ).first()

    if enrollment is None:
        raise ValueError("Student is not enrolled in this course.")

    assessments = list(
        Assessment.objects.filter(course=course).order_by("id")
    )
    enrollment_ids = list(
        Enrollment.objects.filter(course=course).values_list("id", flat=True)
    )
    enrollment_count = len(enrollment_ids)
    weights_complete = _assessment_weights_complete(assessments)

    scores_by_enrollment = {
        enrollment_id: {}
        for enrollment_id in enrollment_ids
    }

    if assessments and enrollment_ids:
        grade_rows = Grade.objects.filter(
            enrollment_id__in=enrollment_ids,
            assessment_id__in=[assessment.id for assessment in assessments]
        ).values_list("enrollment_id", "assessment_id", "score")

        for enrollment_id, assessment_id, score in grade_rows:
            if enrollment_id in scores_by_enrollment:
                scores_by_enrollment[enrollment_id][assessment_id] = score

    student_scores = scores_by_enrollment.get(enrollment.id, {})
    assessment_rows = []

    for assessment in assessments:
        student_score = student_scores.get(assessment.id)
        class_scores = [
            scores.get(assessment.id)
            for scores in scores_by_enrollment.values()
            if scores.get(assessment.id) is not None
        ]
        class_average, contributing_count = _average_measured_scores(
            class_scores
        )
        difference = _score_difference(student_score, class_average)
        student_unmeasured = student_score is None
        class_unmeasured = class_average is None
        class_provisional = (
            class_average is not None
            and contributing_count < enrollment_count
        )

        assessment_rows.append({
            "assessment": assessment,
            "weight": assessment.weight,
            "student_score": student_score,
            "class_average": class_average,
            "difference": difference,
            "comparison": _comparison_status(difference),
            "contributing_count": contributing_count,
            "student_unmeasured": student_unmeasured,
            "class_unmeasured": class_unmeasured,
            "class_provisional": class_provisional,
        })

    (
        student_average,
        student_measured_weight,
        student_measured_count,
    ) = calculate_weighted_course_average(assessments, student_scores)

    student_average_provisional = (
        student_average is not None
        and (
            student_measured_count < len(assessments)
            or not weights_complete
        )
    )

    student_course_averages = []
    provisional_student_average_count = 0

    for enrollment_id in enrollment_ids:
        average, _measured_weight, measured_count = (
            calculate_weighted_course_average(
                assessments,
                scores_by_enrollment.get(enrollment_id, {})
            )
        )
        if average is None:
            continue

        student_course_averages.append(average)
        if measured_count < len(assessments) or not weights_complete:
            provisional_student_average_count += 1

    class_course_average, class_contributing_count = (
        _average_measured_scores(student_course_averages)
    )
    class_course_average_provisional = (
        class_course_average is not None
        and (
            class_contributing_count < enrollment_count
            or provisional_student_average_count > 0
            or not weights_complete
        )
    )
    course_difference = _score_difference(
        student_average,
        class_course_average
    )

    return {
        "course": course,
        "enrollment_count": enrollment_count,
        "assessment_count": len(assessments),
        "weights_complete": weights_complete,
        "assessment_rows": assessment_rows,
        "student_average": student_average,
        "student_average_unmeasured": student_average is None,
        "student_average_provisional": student_average_provisional,
        "student_measured_weight": student_measured_weight,
        "student_measured_count": student_measured_count,
        "class_course_average": class_course_average,
        "class_course_average_unmeasured": class_course_average is None,
        "class_course_average_provisional": class_course_average_provisional,
        "class_contributing_count": class_contributing_count,
        "course_difference": course_difference,
        "course_comparison": _comparison_status(course_difference),
        "has_assessments": bool(assessments),
        "has_measured_results": (
            student_average is not None
            or class_course_average is not None
            or any(
                row["student_score"] is not None
                or row["class_average"] is not None
                for row in assessment_rows
            )
        ),
    }


STANDARD_ASSESSMENT_ORDER = {
    "midterm": 0,
    "project": 1,
    "final": 2,
}


def sort_course_assessments(assessments):
    """
    Order assessments as Midterm, Project, Final, then any additional
    dynamically configured assessments by name and id.
    """
    return sorted(
        assessments,
        key=lambda assessment: (
            STANDARD_ASSESSMENT_ORDER.get(
                (assessment.name or "").strip().casefold(),
                3
            ),
            (assessment.name or "").casefold(),
            assessment.id,
        )
    )


def _weighted_average_payload(assessments, scores_by_assessment_id):
    average, measured_weight, measured_count = (
        calculate_weighted_course_average(
            assessments,
            scores_by_assessment_id
        )
    )
    weights_complete = _assessment_weights_complete(assessments)
    return {
        "average": average,
        "unmeasured": average is None,
        "provisional": (
            average is not None
            and (
                measured_count < len(assessments)
                or not weights_complete
            )
        ),
        "measured_weight": measured_weight,
        "measured_count": measured_count,
    }


def get_grouped_course_grade_cards(
    courses,
    *,
    student=None,
    student_view=False,
):
    """
    Build course-card grade data with a bounded number of queries.

    Student view returns only the selected student's scores.
    Staff view returns one row per enrolled student, plus a class
    average summary that reuses the existing class-average rules.
    """
    courses = list(courses)
    course_ids = [course.id for course in courses]

    if not course_ids:
        return []

    assessments_by_course = {course_id: [] for course_id in course_ids}
    for assessment in Assessment.objects.filter(course_id__in=course_ids):
        assessments_by_course[assessment.course_id].append(assessment)

    for course_id, assessments in assessments_by_course.items():
        assessments_by_course[course_id] = sort_course_assessments(
            assessments
        )

    enrollment_queryset = Enrollment.objects.filter(
        course_id__in=course_ids
    ).select_related("student")

    if student_view:
        if student is None:
            enrollment_queryset = enrollment_queryset.none()
        else:
            enrollment_queryset = enrollment_queryset.filter(student=student)

    enrollments = list(
        enrollment_queryset.order_by(
            "student__last_name",
            "student__first_name",
            "student__student_number",
        )
    )
    enrollments_by_course = {course_id: [] for course_id in course_ids}
    enrollment_ids = []
    for enrollment in enrollments:
        enrollments_by_course[enrollment.course_id].append(enrollment)
        enrollment_ids.append(enrollment.id)

    grades_by_enrollment = {
        enrollment_id: {}
        for enrollment_id in enrollment_ids
    }
    if enrollment_ids:
        for grade in Grade.objects.filter(
            enrollment_id__in=enrollment_ids
        ).select_related("assessment"):
            grades_by_enrollment[grade.enrollment_id][
                grade.assessment_id
            ] = grade

    cards = []
    for course in courses:
        assessments = assessments_by_course.get(course.id, [])
        course_enrollments = enrollments_by_course.get(course.id, [])
        visible_enrollments = course_enrollments

        if student is not None:
            visible_enrollments = [
                enrollment
                for enrollment in course_enrollments
                if enrollment.student_id == student.id
            ]

        if student_view:
            enrollment = (
                visible_enrollments[0] if visible_enrollments else None
            )
            scores = {}
            assessment_rows = []

            if enrollment is not None:
                for assessment in assessments:
                    grade = grades_by_enrollment.get(
                        enrollment.id, {}
                    ).get(assessment.id)
                    score = grade.score if grade is not None else None
                    if score is not None:
                        scores[assessment.id] = score
                    assessment_rows.append({
                        "assessment": assessment,
                        "weight": assessment.weight,
                        "score": score,
                        "grade": grade,
                    })
            else:
                for assessment in assessments:
                    assessment_rows.append({
                        "assessment": assessment,
                        "weight": assessment.weight,
                        "score": None,
                        "grade": None,
                    })

            average_payload = _weighted_average_payload(
                assessments,
                scores
            )
            cards.append({
                "course": course,
                "assessments": assessments,
                "assessment_rows": assessment_rows,
                "weighted_average": average_payload["average"],
                "weighted_average_unmeasured": average_payload["unmeasured"],
                "weighted_average_provisional": average_payload["provisional"],
                "has_assessments": bool(assessments),
            })
            continue

        student_rows = []
        student_course_averages = []
        provisional_student_average_count = 0
        weights_complete = _assessment_weights_complete(assessments)

        for enrollment in course_enrollments:
            scores = {}
            for assessment in assessments:
                grade = grades_by_enrollment.get(
                    enrollment.id, {}
                ).get(assessment.id)
                if grade is not None:
                    scores[assessment.id] = grade.score

            average_payload = _weighted_average_payload(
                assessments,
                scores
            )
            if average_payload["average"] is not None:
                student_course_averages.append(average_payload["average"])
                if average_payload["provisional"]:
                    provisional_student_average_count += 1

        class_assessment_averages = []
        for assessment in assessments:
            class_scores = []
            for enrollment in course_enrollments:
                grade = grades_by_enrollment.get(
                    enrollment.id, {}
                ).get(assessment.id)
                if grade is not None:
                    class_scores.append(grade.score)
            class_average, _contributing_count = _average_measured_scores(
                class_scores
            )
            class_assessment_averages.append({
                "assessment": assessment,
                "average": class_average,
            })

        class_course_average, class_contributing_count = (
            _average_measured_scores(student_course_averages)
        )
        class_course_average_provisional = (
            class_course_average is not None
            and (
                class_contributing_count < len(course_enrollments)
                or provisional_student_average_count > 0
                or not weights_complete
            )
        )

        for enrollment in visible_enrollments:
            cells = []
            scores = {}
            for assessment in assessments:
                grade = grades_by_enrollment.get(
                    enrollment.id, {}
                ).get(assessment.id)
                score = grade.score if grade is not None else None
                if score is not None:
                    scores[assessment.id] = score
                cells.append({
                    "assessment": assessment,
                    "score": score,
                    "grade": grade,
                })

            average_payload = _weighted_average_payload(
                assessments,
                scores
            )
            student_rows.append({
                "student": enrollment.student,
                "enrollment": enrollment,
                "cells": cells,
                "weighted_average": average_payload["average"],
                "weighted_average_unmeasured": average_payload["unmeasured"],
                "weighted_average_provisional": average_payload["provisional"],
            })

        cards.append({
            "course": course,
            "assessments": assessments,
            "student_rows": student_rows,
            "class_assessment_averages": class_assessment_averages,
            "class_course_average": class_course_average,
            "class_course_average_unmeasured": class_course_average is None,
            "class_course_average_provisional": (
                class_course_average_provisional
            ),
            "enrollment_count": len(course_enrollments),
            "has_assessments": bool(assessments),
            "has_students": bool(student_rows),
        })

    return cards
