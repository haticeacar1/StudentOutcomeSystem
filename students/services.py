
from .models import (
    Enrollment,
    LearningOutcome,
    ProgramOutcome,
    Grade,
    AssessmentLearningOutcome,
    LearningOutcomeProgramOutcome,
    Student,
)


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
