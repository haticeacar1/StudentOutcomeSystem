
from django.contrib.auth.views import LoginView
from django.http import Http404
from django.shortcuts import render, redirect, get_object_or_404
from django.db import transaction
from django.db.models import Sum
from django.contrib import messages
from django.utils.translation import gettext as _, ngettext
from django.core.exceptions import PermissionDenied, ValidationError
from .pdf_import import import_program_outcomes_from_pdf

from .csv_import import import_grades_from_csv

from .models import (
    Student,
    Course,
    ProgramOutcome,
    LearningOutcome,
    Assessment,
    Grade,
    AssessmentLearningOutcome,
    Enrollment,
    LearningOutcomeProgramOutcome
)

from .permissions import (
    ADMIN,
    INSTRUCTOR,
    STUDENT,
    DEPARTMENT_HEAD,
    VIEWER,
    has_role,
    role_required,
    is_assigned_instructor,
    is_course_scoped_instructor,
)

from .services import (
    calculate_lo_score,
    calculate_po_score,
    get_combined_po_profile,
    get_department_performance_dashboard,
    get_student_class_average_report,
    get_grouped_course_grade_cards,
)

from .forms import (
    RoleLoginForm,
    StudentForm,
    CourseForm,
    ProgramOutcomeForm,
    LearningOutcomeForm,
    AssessmentForm,
    GradeForm,
    AssessmentLearningOutcomeForm,
    EnrollmentForm,
    LearningOutcomeProgramOutcomeForm,
    GradeCSVUploadForm,
    ProgramOutcomePDFUploadForm

)


class RoleLoginView(LoginView):
    template_name = "registration/login.html"
    authentication_form = RoleLoginForm

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        form = context.get("form")
        selected_role = ""
        if form is not None:
            selected_role = (
                form.data.get("login_role")
                or form.initial.get("login_role")
                or ""
            )
        context["selected_login_role"] = selected_role
        return context


# --------------------------------------------------
# Helper Functions
# --------------------------------------------------

def restrict_assessment_lo_form(form, user):
    """
    Instructor can only select assessments and learning
    outcomes belonging to courses assigned to them.
    """
    if (
        has_role(user, INSTRUCTOR)
        and not has_role(user, ADMIN, DEPARTMENT_HEAD)
    ):
        assigned_courses = Course.objects.filter(instructors=user)

        if 'assessment' in form.fields:
            form.fields['assessment'].queryset = (
                Assessment.objects.filter(course__in=assigned_courses)
            )

        if 'learning_outcome' in form.fields:
            form.fields['learning_outcome'].queryset = (
                LearningOutcome.objects.filter(course__in=assigned_courses)
            )

    return form


# --------------------------------------------------
# Student Views
# --------------------------------------------------

@role_required(ADMIN, INSTRUCTOR, STUDENT, DEPARTMENT_HEAD, VIEWER)
def student_list(request):
    students = Student.objects.all()
    if has_role(request.user, STUDENT):
        students = students.filter(user=request.user)
    elif is_course_scoped_instructor(request.user):
        students = students.filter(
            enrollment__course__instructors=request.user
        ).distinct()

    return render(request, 'students/student_list.html', {
        'students': students
    })


@role_required(ADMIN)
def student_create(request):
    if request.method == 'POST':
        form = StudentForm(request.POST)

        if form.is_valid():
            form.save()
            messages.success(request, _("Student created successfully."))
            return redirect('student_list')
    else:
        form = StudentForm()

    return render(request, 'students/student_form.html', {
        'form': form
    })


@role_required(ADMIN)
def student_edit(request, pk):
    student = get_object_or_404(Student, pk=pk)

    if request.method == 'POST':
        form = StudentForm(request.POST, instance=student)

        if form.is_valid():
            form.save()
            messages.success(request, _("Student updated successfully."))
            return redirect('student_list')
    else:
        form = StudentForm(instance=student)

    return render(request, 'students/student_form.html', {
        'form': form
    })


@role_required(ADMIN)
def student_delete(request, pk):
    student = get_object_or_404(Student, pk=pk)

    if request.method == 'POST':
        student.delete()
        messages.success(request, _("Student deleted successfully."))
        return redirect('student_list')

    return render(request, 'students/student_confirm_delete.html', {
        'student': student
    })


# --------------------------------------------------
# Course Views
# --------------------------------------------------

@role_required(ADMIN, INSTRUCTOR, STUDENT, DEPARTMENT_HEAD, VIEWER)
def course_list(request):
    courses = Course.objects.all()

    if has_role(request.user, STUDENT):
        courses = courses.filter(
            enrollment__student__user=request.user
        ).distinct()
    elif is_course_scoped_instructor(request.user):
        courses = courses.filter(instructors=request.user)

    return render(request, 'students/course_list.html', {
        'courses': courses
    })

@role_required(ADMIN)
def course_create(request):
    if request.method == 'POST':
        form = CourseForm(request.POST)

        if form.is_valid():
            form.save()
            messages.success(request, _("Course created successfully."))
            return redirect('course_list')
    else:
        form = CourseForm()

    return render(request, 'students/course_form.html', {
        'form': form
    })


@role_required(ADMIN)
def course_edit(request, pk):
    course = get_object_or_404(Course, pk=pk)

    if request.method == 'POST':
        form = CourseForm(request.POST, instance=course)

        if form.is_valid():
            form.save()
            messages.success(request, _("Course updated successfully."))
            return redirect('course_list')
    else:
        form = CourseForm(instance=course)

    return render(request, 'students/course_form.html', {
        'form': form,
        'is_edit': True
    })


@role_required(ADMIN)
def course_delete(request, pk):
    course = get_object_or_404(Course, pk=pk)

    if request.method == 'POST':
        course.delete()
        messages.success(request, _("Course deleted successfully."))
        return redirect('course_list')

    return render(request, 'students/course_confirm_delete.html', {
        'course': course
    })


# --------------------------------------------------
# Program Outcome Views
# --------------------------------------------------

@role_required(ADMIN, INSTRUCTOR, STUDENT, DEPARTMENT_HEAD, VIEWER)
def program_outcome_list(request):
    outcomes = ProgramOutcome.objects.all().order_by('code')

    return render(request, 'students/program_outcome_list.html', {
        'outcomes': outcomes
    })


@role_required(ADMIN, DEPARTMENT_HEAD)
def program_outcome_create(request):
    if request.method == 'POST':
        form = ProgramOutcomeForm(request.POST)

        if form.is_valid():
            form.save()
            messages.success(request, _("Program Outcome created successfully."))
            return redirect('program_outcome_list')
    else:
        form = ProgramOutcomeForm()

    return render(request, 'students/program_outcome_form.html', {
        'form': form
    })

@role_required(ADMIN, DEPARTMENT_HEAD)
def program_outcome_pdf_upload(request):

    if request.method == "POST":

        form = ProgramOutcomePDFUploadForm(
            request.POST,
            request.FILES
        )

        if form.is_valid():

            try:
                created, skipped = import_program_outcomes_from_pdf(
                    form.cleaned_data["pdf_file"]
                )

            except ValidationError as error:
                form.add_error("pdf_file", error)

            else:
                messages.success(
                    request,
                    _("PDF import complete: %(created)d added, %(skipped)d already existed.")
                    % {"created": created, "skipped": skipped}
                )

                return redirect("program_outcome_list")

    else:
        form = ProgramOutcomePDFUploadForm()

    return render(
        request,
        "students/program_outcome_pdf_upload.html",
        {"form": form}
    )


@role_required(ADMIN, DEPARTMENT_HEAD)
def program_outcome_edit(request, pk):
    outcome = get_object_or_404(ProgramOutcome, pk=pk)

    if request.method == 'POST':
        form = ProgramOutcomeForm(request.POST, instance=outcome)

        if form.is_valid():
            form.save()
            messages.success(request, _("Program Outcome updated successfully."))
            return redirect('program_outcome_list')
    else:
        form = ProgramOutcomeForm(instance=outcome)

    return render(request, 'students/program_outcome_form.html', {
        'form': form
    })


@role_required(ADMIN, DEPARTMENT_HEAD)
def program_outcome_delete(request, pk):
    outcome = get_object_or_404(ProgramOutcome, pk=pk)

    if request.method == 'POST':
        outcome.delete()
        messages.success(request, _("Program Outcome deleted successfully."))
        return redirect('program_outcome_list')

    return render(request, 'students/program_outcome_confirm_delete.html', {
        'outcome': outcome
    })


# --------------------------------------------------
# Learning Outcome Views
# --------------------------------------------------

@role_required(ADMIN, INSTRUCTOR, STUDENT, DEPARTMENT_HEAD, VIEWER)
def learning_outcome_list(request):
    outcomes = LearningOutcome.objects.select_related('course').all()

    if has_role(request.user, STUDENT):
        outcomes = outcomes.filter(
            course__enrollment__student__user=request.user
        ).distinct()
    elif is_course_scoped_instructor(request.user):
        outcomes = outcomes.filter(course__instructors=request.user)

    return render(request, 'students/learning_outcome_list.html', {
        'outcomes': outcomes
    })


@role_required(ADMIN, INSTRUCTOR)
def learning_outcome_create(request):
    if request.method == 'POST':
        form = LearningOutcomeForm(request.POST, user=request.user)

        if form.is_valid():
            form.save()
            messages.success(request, _("Learning Outcome created successfully."))
            return redirect('learning_outcome_list')
    else:
        form = LearningOutcomeForm(user=request.user)

    return render(request, 'students/learning_outcome_form.html', {
        'form': form
    })


@role_required(ADMIN, INSTRUCTOR)
def learning_outcome_edit(request, pk):
    outcome = get_object_or_404(LearningOutcome, pk=pk)

    if (
        has_role(request.user, INSTRUCTOR)
        and not has_role(request.user, ADMIN, DEPARTMENT_HEAD)
        and not is_assigned_instructor(request.user, outcome.course)
    ):
        raise PermissionDenied

    if request.method == 'POST':
        form = LearningOutcomeForm(
            request.POST,
            instance=outcome,
            user=request.user
        )

        if form.is_valid():
            form.save()
            messages.success(request, _("Learning Outcome updated successfully."))
            return redirect('learning_outcome_list')
    else:
        form = LearningOutcomeForm(
            instance=outcome,
            user=request.user
        )

    return render(request, 'students/learning_outcome_form.html', {
        'form': form
    })


@role_required(ADMIN, INSTRUCTOR)
def learning_outcome_delete(request, pk):
    outcome = get_object_or_404(LearningOutcome, pk=pk)

    if (
        has_role(request.user, INSTRUCTOR)
        and not has_role(request.user, ADMIN, DEPARTMENT_HEAD)
        and not is_assigned_instructor(request.user, outcome.course)
    ):
        raise PermissionDenied

    if request.method == 'POST':
        outcome.delete()
        messages.success(request, _("Learning Outcome deleted successfully."))
        return redirect('learning_outcome_list')

    return render(request, 'students/learning_outcome_confirm_delete.html', {
        'outcome': outcome
    })


# --------------------------------------------------
# Assessment Views
# --------------------------------------------------

@role_required(ADMIN, INSTRUCTOR, STUDENT, DEPARTMENT_HEAD, VIEWER)
def assessment_list(request):
    assessments = Assessment.objects.select_related('course').all()

    course_totals = Course.objects.annotate(
        total_weight=Sum('assessment__weight')
    ).filter(
        total_weight__isnull=False
    ).order_by('course_code')

    if has_role(request.user, STUDENT):
        assessments = assessments.filter(
            course__enrollment__student__user=request.user
        ).distinct()
        course_totals = course_totals.filter(
            enrollment__student__user=request.user
        ).distinct()
    elif is_course_scoped_instructor(request.user):
        assessments = assessments.filter(course__instructors=request.user)
        course_totals = course_totals.filter(instructors=request.user)

    return render(request, 'students/assessment_list.html', {
        'assessments': assessments,
        'course_totals': course_totals,
    })


@role_required(ADMIN, DEPARTMENT_HEAD)
def assessment_create(request):
    if request.method == 'POST':
        form = AssessmentForm(request.POST, user=request.user)

        if form.is_valid():
            form.save()
            messages.success(request, _("Assessment created successfully."))
            return redirect('assessment_list')
    else:
        form = AssessmentForm(user=request.user)

    return render(request, 'students/assessment_form.html', {
        'form': form
    })


@role_required(ADMIN, DEPARTMENT_HEAD)
def assessment_edit(request, pk):
    assessment = get_object_or_404(Assessment, pk=pk)

    if (
        has_role(request.user, INSTRUCTOR)
        and not has_role(request.user, ADMIN, DEPARTMENT_HEAD)
        and not is_assigned_instructor(request.user, assessment.course)
    ):
        raise PermissionDenied

    if request.method == 'POST':
        form = AssessmentForm(
            request.POST,
            instance=assessment,
            user=request.user
        )

        if form.is_valid():
            form.save()
            messages.success(request, _("Assessment updated successfully."))
            return redirect('assessment_list')
    else:
        form = AssessmentForm(
            instance=assessment,
            user=request.user
        )

    return render(request, 'students/assessment_form.html', {
        'form': form
    })


@role_required(ADMIN, DEPARTMENT_HEAD)
def assessment_delete(request, pk):
    assessment = get_object_or_404(Assessment, pk=pk)

    if (
        has_role(request.user, INSTRUCTOR)
        and not has_role(request.user, ADMIN, DEPARTMENT_HEAD)
        and not is_assigned_instructor(request.user, assessment.course)
    ):
        raise PermissionDenied

    if request.method == 'POST':
        assessment.delete()
        messages.success(request, _("Assessment deleted successfully."))
        return redirect('assessment_list')

    return render(request, 'students/assessment_confirm_delete.html', {
        'assessment': assessment
    })


# --------------------------------------------------
# Grade Views
# --------------------------------------------------

def _accessible_grade_courses(user):
    if has_role(user, STUDENT):
        return Course.objects.filter(
            enrollment__student__user=user
        ).distinct().order_by("course_code")

    if (
        has_role(user, INSTRUCTOR)
        and not has_role(user, ADMIN, DEPARTMENT_HEAD)
    ):
        return Course.objects.filter(
            instructors=user
        ).order_by("course_code")

    return Course.objects.all().order_by("course_code")


def _accessible_grade_students(courses, selected_course=None):
    enrollments = Enrollment.objects.filter(course__in=courses)
    if selected_course is not None:
        enrollments = enrollments.filter(course=selected_course)

    student_ids = enrollments.values_list("student_id", flat=True)
    return Student.objects.filter(id__in=student_ids).order_by(
        "last_name",
        "first_name",
        "student_number",
    )


@role_required(ADMIN, INSTRUCTOR, DEPARTMENT_HEAD, STUDENT, VIEWER)
def grade_list(request):
    grades = Grade.objects.select_related(
        'enrollment__student',
        'enrollment__course',
        'assessment'
    )

    student_view = has_role(request.user, STUDENT)
    selected_student = None
    selected_course = None
    requested_course_id = _parse_optional_pk(request.GET.get("course"))
    requested_student_id = _parse_optional_pk(request.GET.get("student"))

    if student_view:
        grades = grades.filter(
            enrollment__student__user=request.user
        )
        selected_student = Student.objects.filter(
            user=request.user
        ).first()

        if (
            requested_student_id is not None
            and (
                selected_student is None
                or requested_student_id != selected_student.pk
            )
        ):
            raise PermissionDenied
    elif (
        has_role(request.user, INSTRUCTOR)
        and not has_role(request.user, ADMIN, DEPARTMENT_HEAD)
    ):
        grades = grades.filter(
            enrollment__course__instructors=request.user
        )

    accessible_courses = _accessible_grade_courses(request.user)
    filter_courses = list(accessible_courses)

    if requested_course_id:
        selected_course = get_object_or_404(
            accessible_courses,
            pk=requested_course_id
        )
        accessible_courses = accessible_courses.filter(
            pk=selected_course.pk
        )

    filter_students = []
    if not student_view:
        filter_students = list(
            _accessible_grade_students(
                filter_courses,
                selected_course=selected_course
            )
        )

        if requested_student_id:
            selected_student = get_object_or_404(
                Student.objects.filter(
                    id__in=[student.id for student in filter_students]
                ),
                pk=requested_student_id
            )
            accessible_courses = accessible_courses.filter(
                enrollment__student=selected_student
            ).distinct()

    course_cards = get_grouped_course_grade_cards(
        accessible_courses.order_by("course_code"),
        student=selected_student,
        student_view=student_view,
    )

    return render(request, 'students/grade_list.html', {
        'grades': grades,
        'course_cards': course_cards,
        'filter_courses': filter_courses,
        'filter_students': filter_students,
        'selected_course': selected_course,
        'selected_student': selected_student,
        'student_view': student_view,
        'can_filter_students': not student_view,
    })


@role_required(ADMIN, INSTRUCTOR)
def grade_create(request):
    if request.method == 'POST':
        form = GradeForm(request.POST, user=request.user)

        if form.is_valid():
            form.save()
            messages.success(request, _("Grade created successfully."))
            return redirect('grade_list')
    else:
        form = GradeForm(user=request.user)

    return render(request, 'students/grade_form.html', {
        'form': form
    })


@role_required(ADMIN, INSTRUCTOR)
def grade_edit(request, pk):
    if request.method == 'POST':
        with transaction.atomic():
            grade = get_object_or_404(
                Grade.objects.select_for_update(),
                pk=pk
            )

            if (
                has_role(request.user, INSTRUCTOR)
                and not has_role(request.user, ADMIN)
                and not is_assigned_instructor(
                    request.user,
                    grade.enrollment.course
                )
            ):
                raise PermissionDenied

            form = GradeForm(
                request.POST,
                instance=grade,
                user=request.user
            )

            if form.is_valid():
                form.save()
                messages.success(request, _("Grade updated successfully."))
                return redirect('grade_list')
    else:
        grade = get_object_or_404(Grade, pk=pk)

        if (
            has_role(request.user, INSTRUCTOR)
            and not has_role(request.user, ADMIN)
            and not is_assigned_instructor(
                request.user,
                grade.enrollment.course
            )
        ):
            raise PermissionDenied

        form = GradeForm(instance=grade, user=request.user)

    return render(request, 'students/grade_form.html', {
        'form': form
    })


@role_required(ADMIN, INSTRUCTOR)
def grade_delete(request, pk):
    grade = get_object_or_404(Grade, pk=pk)

    if (
        has_role(request.user, INSTRUCTOR)
        and not has_role(request.user, ADMIN)
        and not is_assigned_instructor(
            request.user,
            grade.enrollment.course
        )
    ):
        raise PermissionDenied

    if request.method == 'POST':
        grade.delete()
        messages.success(request, _("Grade deleted successfully."))
        return redirect('grade_list')

    return render(request, 'students/grade_confirm_delete.html', {
        'grade': grade
    })


@role_required(ADMIN, INSTRUCTOR)
def grade_csv_upload(request):
    errors = []

    if request.method == 'POST':
        form = GradeCSVUploadForm(request.POST, request.FILES)
    else:
        form = GradeCSVUploadForm()

    if (
        has_role(request.user, INSTRUCTOR)
        and not has_role(request.user, ADMIN)
    ):
        form.fields['assessment'].queryset = Assessment.objects.filter(
            course__instructors=request.user
        )

    if request.method == 'POST' and is_course_scoped_instructor(request.user):
        assessment_id = request.POST.get('assessment')
        if assessment_id:
            assessment = Assessment.objects.filter(pk=assessment_id).first()
            if (
                assessment is not None
                and not is_assigned_instructor(request.user, assessment.course)
            ):
                raise PermissionDenied

    if request.method == 'POST' and form.is_valid():
        saved_count, errors = import_grades_from_csv(
            form.cleaned_data['csv_file'],
            form.cleaned_data['assessment']
        )

        if not errors:
            messages.success(
                request,
                ngettext(
                    "%(count)d grade was saved.",
                    "%(count)d grades were saved.",
                    saved_count
                ) % {'count': saved_count}
            )
            return redirect('grade_list')

        if errors:
            messages.error(
                request,
                _("Some grades could not be imported. Review the errors below.")
            )

    return render(request, 'students/grade_csv_upload.html', {
        'form': form,
        'errors': errors
    })


# --------------------------------------------------
# Assessment - Learning Outcome Mapping
# --------------------------------------------------

@role_required(ADMIN, INSTRUCTOR, STUDENT, DEPARTMENT_HEAD, VIEWER)
def assessment_lo_list(request):
    mappings = AssessmentLearningOutcome.objects.select_related(
        'assessment__course',
        'learning_outcome__course'
    ).all()

    if has_role(request.user, STUDENT):
        mappings = mappings.filter(
            assessment__course__enrollment__student__user=request.user
        ).distinct()
    elif is_course_scoped_instructor(request.user):
        mappings = mappings.filter(
            assessment__course__instructors=request.user,
            learning_outcome__course__instructors=request.user
        )

    return render(request, 'students/assessment_lo_list.html', {
        'mappings': mappings,
        'can_manage_mappings': has_role(
            request.user, ADMIN, INSTRUCTOR
        )
    })

@role_required(ADMIN, INSTRUCTOR)
def assessment_lo_create(request):
    if request.method == 'POST':
        form = AssessmentLearningOutcomeForm(request.POST)
    else:
        form = AssessmentLearningOutcomeForm()

    restrict_assessment_lo_form(form, request.user)

    if request.method == 'POST' and form.is_valid():
        form.save()
        messages.success(request, _("Assessment-LO mapping created successfully."))
        return redirect('assessment_lo_list')

    return render(request, 'students/assessment_lo_form.html', {
        'form': form
    })

@role_required(ADMIN, INSTRUCTOR)
def assessment_lo_edit(request, pk):
    mappings = AssessmentLearningOutcome.objects.all()

    if (
        has_role(request.user, INSTRUCTOR)
        and not has_role(request.user, ADMIN)
    ):
        mappings = mappings.filter(
            assessment__course__instructors=request.user,
            learning_outcome__course__instructors=request.user
        )

    mapping = get_object_or_404(mappings, pk=pk)

    if request.method == 'POST':
        form = AssessmentLearningOutcomeForm(
            request.POST,
            instance=mapping
        )
    else:
        form = AssessmentLearningOutcomeForm(instance=mapping)

    restrict_assessment_lo_form(form, request.user)

    if request.method == 'POST' and form.is_valid():
        form.save()
        messages.success(request, _("Assessment-LO mapping updated successfully."))
        return redirect('assessment_lo_list')

    return render(request, 'students/assessment_lo_form.html', {
        'form': form,
        'is_edit': True
    })


@role_required(ADMIN, INSTRUCTOR)
def assessment_lo_delete(request, pk):
    mappings = AssessmentLearningOutcome.objects.all()

    if (
        has_role(request.user, INSTRUCTOR)
        and not has_role(request.user, ADMIN)
    ):
        mappings = mappings.filter(
            assessment__course__instructors=request.user,
            learning_outcome__course__instructors=request.user
        )

    mapping = get_object_or_404(mappings, pk=pk)

    if request.method == 'POST':
        mapping.delete()
        messages.success(request, _("Assessment-LO mapping deleted successfully."))
        return redirect('assessment_lo_list')

    return render(
        request,
        'students/assessment_lo_confirm_delete.html',
        {'mapping': mapping}
    )

# --------------------------------------------------
# Enrollment Views
# --------------------------------------------------

@role_required(ADMIN, INSTRUCTOR, STUDENT, DEPARTMENT_HEAD, VIEWER)
def enrollment_list(request):
    enrollments = Enrollment.objects.select_related(
        'student',
        'course'
    ).all()

    if has_role(request.user, STUDENT):
        enrollments = enrollments.filter(
            student__user=request.user
        )
    elif (
        has_role(request.user, INSTRUCTOR)
        and not has_role(request.user, ADMIN)
    ):
        enrollments = enrollments.filter(
            course__instructors=request.user
        )

    return render(request, 'students/enrollment_list.html', {
        'enrollments': enrollments
    })


@role_required(ADMIN)
def enrollment_create(request):
    if request.method == 'POST':
        form = EnrollmentForm(request.POST)

        if form.is_valid():
            form.save()
            messages.success(request, _("Enrollment created successfully."))
            return redirect('enrollment_list')
    else:
        form = EnrollmentForm()

    return render(request, 'students/enrollment_form.html', {
        'form': form
    })


@role_required(ADMIN)
def enrollment_edit(request, pk):
    enrollment = get_object_or_404(Enrollment, pk=pk)

    if request.method == 'POST':
        form = EnrollmentForm(request.POST, instance=enrollment)

        if form.is_valid():
            form.save()
            messages.success(request, _("Enrollment updated successfully."))
            return redirect('enrollment_list')
    else:
        form = EnrollmentForm(instance=enrollment)

    return render(request, 'students/enrollment_form.html', {
        'form': form
    })


@role_required(ADMIN)
def enrollment_delete(request, pk):
    enrollment = get_object_or_404(Enrollment, pk=pk)

    if request.method == 'POST':
        enrollment.delete()
        messages.success(request, _("Enrollment deleted successfully."))
        return redirect('enrollment_list')

    return render(request, 'students/enrollment_confirm_delete.html', {
        'enrollment': enrollment
    })


# --------------------------------------------------
# Dashboard
# --------------------------------------------------

@role_required(ADMIN, INSTRUCTOR, DEPARTMENT_HEAD, STUDENT, VIEWER)
def dashboard(request):

    if has_role(request.user, ADMIN, DEPARTMENT_HEAD, VIEWER):
        context = {
            'student_count': Student.objects.count(),
            'course_count': Course.objects.count(),
            'po_count': ProgramOutcome.objects.count(),
            'lo_count': LearningOutcome.objects.count(),
            'assessment_count': Assessment.objects.count(),
            'enrollment_count': Enrollment.objects.count(),
            'grade_count': Grade.objects.count(),
        }

    elif has_role(request.user, STUDENT):
        student = Student.objects.filter(user=request.user).first()

        enrollments = Enrollment.objects.filter(student=student) if student else Enrollment.objects.none()
        courses = Course.objects.filter(enrollment__in=enrollments).distinct()

        learning_outcomes = LearningOutcome.objects.filter(
            course__in=courses
        )

        if student:
            po_results = get_combined_po_profile(student)
        else:
            po_results = [
                {
                    'outcome': po,
                    'score': None,
                    'contributing_course_count': 0,
                }
                for po in ProgramOutcome.objects.all().order_by('code')
            ]

        context = {
            'student_count': 1 if student else 0,
            'course_count': courses.count(),
            'po_count': LearningOutcomeProgramOutcome.objects.filter(
                learning_outcome__in=learning_outcomes
            ).values('program_outcome').distinct().count(),
            'lo_count': learning_outcomes.count(),
            'assessment_count': Assessment.objects.filter(
                course__in=courses
            ).count(),
            'enrollment_count': enrollments.count(),
            'grade_count': Grade.objects.filter(
                enrollment__in=enrollments
            ).count(),
            'show_student_po_chart': True,
            'student_profile': student,
            'po_results': po_results,
        }

    else:
        assigned_courses = Course.objects.filter(
            instructors=request.user
        )

        enrollments = Enrollment.objects.filter(
            course__in=assigned_courses
        )

        learning_outcomes = LearningOutcome.objects.filter(
            course__in=assigned_courses
        )

        context = {
            'student_count': enrollments.values(
                'student'
            ).distinct().count(),
            'course_count': assigned_courses.count(),
            'po_count': LearningOutcomeProgramOutcome.objects.filter(
                learning_outcome__in=learning_outcomes
            ).values('program_outcome').distinct().count(),
            'lo_count': learning_outcomes.count(),
            'assessment_count': Assessment.objects.filter(
                course__in=assigned_courses
            ).count(),
            'enrollment_count': enrollments.count(),
            'grade_count': Grade.objects.filter(
                enrollment__in=enrollments
            ).count(),
        }

    return render(request, 'students/dashboard.html', context)


# --------------------------------------------------
# Learning Outcome - Program Outcome Mapping
# --------------------------------------------------

@role_required(ADMIN, INSTRUCTOR, STUDENT, DEPARTMENT_HEAD, VIEWER)
def lo_po_list(request):
    mappings = LearningOutcomeProgramOutcome.objects.select_related(
        'learning_outcome',
        'program_outcome'
    )

    if has_role(request.user, STUDENT):
        mappings = mappings.filter(
            learning_outcome__course__enrollment__student__user=request.user
        ).distinct()
    elif is_course_scoped_instructor(request.user):
        mappings = mappings.filter(
            learning_outcome__course__instructors=request.user
        )

    return render(request, 'students/lo_po_list.html', {
        'mappings': mappings
    })


@role_required(ADMIN, DEPARTMENT_HEAD)
def lo_po_create(request):
    if request.method == 'POST':
        form = LearningOutcomeProgramOutcomeForm(request.POST)

        if form.is_valid():
            form.save()
            messages.success(request, _("LO-PO mapping created successfully."))
            return redirect('lo_po_list')
    else:
        form = LearningOutcomeProgramOutcomeForm()

    return render(request, 'students/lo_po_form.html', {
        'form': form
    })


@role_required(ADMIN, DEPARTMENT_HEAD)
def lo_po_edit(request, pk):
    mapping = get_object_or_404(
        LearningOutcomeProgramOutcome,
        pk=pk
    )

    if request.method == 'POST':
        form = LearningOutcomeProgramOutcomeForm(
            request.POST,
            instance=mapping
        )

        if form.is_valid():
            form.save()
            messages.success(request, _("LO-PO mapping updated successfully."))
            return redirect('lo_po_list')
    else:
        form = LearningOutcomeProgramOutcomeForm(
            instance=mapping
        )

    return render(request, 'students/lo_po_form.html', {
        'form': form
    })


@role_required(ADMIN, DEPARTMENT_HEAD)
def lo_po_delete(request, pk):
    mapping = get_object_or_404(
        LearningOutcomeProgramOutcome,
        pk=pk
    )

    if request.method == 'POST':
        mapping.delete()
        messages.success(request, _("LO-PO mapping deleted successfully."))
        return redirect('lo_po_list')

    return render(request, 'students/lo_po_confirm_delete.html', {
        'mapping': mapping
    })


# --------------------------------------------------
# Performance Results
# --------------------------------------------------

@role_required(ADMIN, INSTRUCTOR, DEPARTMENT_HEAD, STUDENT, VIEWER)
def performance_results(request):

    enrollments = Enrollment.objects.select_related(
        'student',
        'course'
    )

    if has_role(request.user, STUDENT):
        enrollments = enrollments.filter(
            student__user=request.user
        )

    elif (
        has_role(request.user, INSTRUCTOR)
        and not has_role(request.user, ADMIN, DEPARTMENT_HEAD)
    ):
        enrollments = enrollments.filter(
            course__instructors=request.user
        )

    selected_id = _parse_optional_pk(request.GET.get('enrollment'))

    if selected_id:
        selected_enrollment = get_object_or_404(
            enrollments,
            pk=selected_id
        )
    else:
        selected_enrollment = enrollments.first()

    lo_results = []
    po_results = []

    if selected_enrollment:
        learning_outcomes = LearningOutcome.objects.filter(
            course=selected_enrollment.course
        )

        for lo in learning_outcomes:
            score = calculate_lo_score(
                selected_enrollment.id,
                lo.id
            )

            lo_results.append({
                'outcome': lo,
                'score': score
            })

        mappings = LearningOutcomeProgramOutcome.objects.filter(
            learning_outcome__course=selected_enrollment.course
        ).select_related('program_outcome')

        program_outcomes = {}

        for mapping in mappings:
            program_outcomes[mapping.program_outcome_id] = (
                mapping.program_outcome
            )

        for po in program_outcomes.values():
            score = calculate_po_score(
                selected_enrollment.id,
                po.id
            )

            po_results.append({
                'outcome': po,
                'score': score
            })

    context = {
        'enrollments': enrollments,
        'selected_enrollment': selected_enrollment,
        'lo_results': lo_results,
        'po_results': po_results,
    }

    return render(
        request,
        'students/performance_results.html',
        context
    )


# --------------------------------------------------
# Course Program Outcome Report
# --------------------------------------------------

@role_required(ADMIN, INSTRUCTOR, STUDENT, DEPARTMENT_HEAD, VIEWER)
def course_po_report(request):
    from django.db import connection

    courses = Course.objects.all().order_by('id')

    if has_role(request.user, STUDENT):
        courses = courses.filter(
            enrollment__student__user=request.user
        ).distinct()
    elif is_course_scoped_instructor(request.user):
        courses = courses.filter(instructors=request.user)

    selected_course = None
    po_results = []

    course_id = _parse_optional_pk(request.GET.get('course'))

    if course_id:
        selected_course = get_object_or_404(
            courses,
            pk=course_id
        )

        if connection.vendor == 'postgresql':

            with connection.cursor() as cursor:
                cursor.execute("""
                    SELECT
                        program_outcome_id,
                        student_count,
                        average_score
                    FROM course_po_report_mv
                    WHERE course_id = %s
                    ORDER BY program_outcome_id
                """, [selected_course.id])

                rows = cursor.fetchall()

            outcomes = ProgramOutcome.objects.in_bulk(
                [row[0] for row in rows]
            )

            for po_id, student_count, average_score in rows:
                if po_id in outcomes:
                    po_results.append({
                        'outcome': outcomes[po_id],
                        'student_count': student_count,
                        'average_score': average_score,
                    })

        else:
            enrollments = Enrollment.objects.filter(
                course=selected_course
            )

            mappings = LearningOutcomeProgramOutcome.objects.filter(
                learning_outcome__course=selected_course
            ).select_related('program_outcome')

            program_outcomes = {
                mapping.program_outcome_id: mapping.program_outcome
                for mapping in mappings
            }

            for po in program_outcomes.values():
                scores = []

                for enrollment in enrollments:
                    score = calculate_po_score(
                        enrollment.id,
                        po.id
                    )

                    if score is not None:
                        scores.append(score)

                average_score = (
                    round(sum(scores) / len(scores), 2)
                    if scores else None
                )

                po_results.append({
                    'outcome': po,
                    'student_count': len(scores),
                    'average_score': average_score,
                })

    return render(request, 'students/course_po_report.html', {
        'courses': courses,
        'selected_course': selected_course,
        'po_results': po_results,
    })


# --------------------------------------------------
# Combined Student Program Outcome Profile
# --------------------------------------------------

def _can_select_combined_po_student(user):
    return has_role(user, ADMIN, DEPARTMENT_HEAD)


def _combined_po_profile_denied_for_role(user):
    """
    Instructor and Viewer accounts cannot open the combined profile,
    even if another allowed role is also assigned.
    """
    if has_role(user, ADMIN, DEPARTMENT_HEAD):
        return False

    return has_role(user, INSTRUCTOR, VIEWER)


@role_required(ADMIN, STUDENT, DEPARTMENT_HEAD)
def combined_po_profile(request, student_id=None):
    if _combined_po_profile_denied_for_role(request.user):
        raise PermissionDenied

    can_select_student = _can_select_combined_po_student(request.user)
    students = Student.objects.none()
    selected_student = None
    requested_student_id = student_id

    if requested_student_id is None:
        requested_student_id = request.GET.get("student") or None

    if can_select_student:
        students = Student.objects.all().order_by(
            "last_name",
            "first_name",
            "student_number"
        )

        if requested_student_id:
            selected_student = get_object_or_404(
                students,
                pk=_parse_optional_pk(requested_student_id)
            )
        else:
            selected_student = students.first()
    else:
        selected_student = Student.objects.filter(
            user=request.user
        ).first()

        if selected_student is None:
            raise PermissionDenied

        if (
            requested_student_id is not None
            and str(selected_student.pk) != str(requested_student_id)
        ):
            raise PermissionDenied

    po_results = []
    enrollment_count = 0

    if selected_student:
        po_results = get_combined_po_profile(selected_student)
        enrollment_count = Enrollment.objects.filter(
            student=selected_student
        ).count()

    return render(request, "students/combined_po_profile.html", {
        "students": students,
        "selected_student": selected_student,
        "can_select_student": can_select_student,
        "po_results": po_results,
        "enrollment_count": enrollment_count,
        "measured_count": sum(
            1 for result in po_results if result["score"] is not None
        ),
    })


# --------------------------------------------------
# Student Grades vs Class Average
# --------------------------------------------------

def _parse_optional_pk(value):
    if value is None or value == "":
        return None

    if isinstance(value, str):
        value = value.strip()
        if not value:
            return None

    try:
        pk = int(value)
    except (TypeError, ValueError):
        raise Http404

    if pk < 1 or pk > 9223372036854775807:
        raise Http404

    return pk


def _staff_class_average_courses(user):
    if has_role(user, ADMIN, DEPARTMENT_HEAD):
        return Course.objects.all().order_by("course_code")

    if has_role(user, INSTRUCTOR):
        return Course.objects.filter(instructors=user).order_by(
            "course_code"
        )

    return Course.objects.none()


def _can_select_class_average_student(user):
    return has_role(user, ADMIN, DEPARTMENT_HEAD, INSTRUCTOR)


@role_required(ADMIN, INSTRUCTOR, STUDENT, DEPARTMENT_HEAD)
def student_class_average(request):
    can_select_student = _can_select_class_average_student(request.user)
    requested_course_id = _parse_optional_pk(request.GET.get("course"))
    requested_student_id = _parse_optional_pk(request.GET.get("student"))
    selected_course = None
    selected_student = None
    students = []
    report = None

    if can_select_student:
        allowed_courses = _staff_class_average_courses(request.user)
        courses = list(allowed_courses)

        if requested_course_id:
            selected_course = get_object_or_404(
                allowed_courses,
                pk=requested_course_id
            )
        elif courses:
            selected_course = courses[0]

        if selected_course:
            course_enrollments = list(
                Enrollment.objects.filter(course=selected_course)
                .select_related("student")
                .order_by(
                    "student__last_name",
                    "student__first_name",
                    "student__student_number"
                )
            )
            students = [
                enrollment.student for enrollment in course_enrollments
            ]

            if requested_student_id:
                selected_enrollment = get_object_or_404(
                    Enrollment.objects.filter(course=selected_course),
                    student_id=requested_student_id
                )
                selected_student = selected_enrollment.student
            elif students:
                selected_student = students[0]
    else:
        selected_student = Student.objects.filter(
            user=request.user
        ).first()

        if selected_student is None:
            raise PermissionDenied

        if (
            requested_student_id is not None
            and requested_student_id != selected_student.pk
        ):
            raise PermissionDenied

        enrollments = list(
            Enrollment.objects.filter(student=selected_student)
            .select_related("course")
            .order_by("course__course_code")
        )
        courses = [enrollment.course for enrollment in enrollments]

        if enrollments:
            if requested_course_id:
                selected_enrollment = get_object_or_404(
                    Enrollment.objects.filter(
                        student=selected_student
                    ).select_related("course"),
                    course_id=requested_course_id
                )
                selected_course = selected_enrollment.course
            else:
                selected_course = enrollments[0].course

    if selected_course and selected_student:
        report = get_student_class_average_report(
            selected_student,
            selected_course
        )

    return render(request, "students/student_class_average.html", {
        "student": selected_student,
        "students": students,
        "courses": courses,
        "selected_course": selected_course,
        "report": report,
        "can_select_student": can_select_student,
    })


# --------------------------------------------------
# Department Performance Dashboard
# --------------------------------------------------

@role_required(ADMIN, DEPARTMENT_HEAD)
def department_performance_dashboard(request):
    context = get_department_performance_dashboard()
    return render(
        request,
        "students/department_performance_dashboard.html",
        context
    )
