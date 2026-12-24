import math

from django import forms
from django.contrib.auth.forms import AuthenticationForm
from django.core.exceptions import ValidationError
from django.utils.translation import gettext_lazy as _
from .pdf_import import MAX_PDF_SIZE

from .permissions import (
    ADMIN,
    INSTRUCTOR,
    STUDENT,
    DEPARTMENT_HEAD,
    VIEWER,
    has_role,
)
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


LOGIN_ROLE_STUDENT = "student"
LOGIN_ROLE_INSTRUCTOR = "instructor"
LOGIN_ROLE_DEPARTMENT_HEAD = "department_head"
LOGIN_ROLE_ADMIN = "admin"

LOGIN_ROLE_CHOICES = (
    (LOGIN_ROLE_STUDENT, _("Student")),
    (LOGIN_ROLE_INSTRUCTOR, _("Instructor")),
    (LOGIN_ROLE_DEPARTMENT_HEAD, _("Department Head")),
    (LOGIN_ROLE_ADMIN, _("Admin or Viewer")),
)


def login_role_authorized(user, login_role):
    """Return whether the authenticated user may use the selected login role."""
    if login_role == LOGIN_ROLE_STUDENT:
        return has_role(user, STUDENT)
    if login_role == LOGIN_ROLE_INSTRUCTOR:
        return has_role(user, INSTRUCTOR)
    if login_role == LOGIN_ROLE_DEPARTMENT_HEAD:
        return has_role(user, DEPARTMENT_HEAD)
    if login_role == LOGIN_ROLE_ADMIN:
        return has_role(user, ADMIN, VIEWER)
    return False


class RoleLoginForm(AuthenticationForm):
    login_role = forms.ChoiceField(
        choices=LOGIN_ROLE_CHOICES,
        required=False,
        widget=forms.RadioSelect,
    )

    error_messages = {
        **AuthenticationForm.error_messages,
        "invalid_login": _(
            "Invalid username or password. Please try again."
        ),
        "role_required": _("Please select a login role."),
        "role_mismatch": _(
            "Your account is not authorized for the selected login role. "
            "Please select the correct role."
        ),
    }

    def confirm_login_allowed(self, user):
        super().confirm_login_allowed(user)

        login_role = self.cleaned_data.get("login_role")
        if not login_role:
            raise ValidationError(
                self.error_messages["role_required"],
                code="role_required",
            )

        if not login_role_authorized(user, login_role):
            raise ValidationError(
                self.error_messages["role_mismatch"],
                code="role_mismatch",
            )


class StudentForm(forms.ModelForm):
    class Meta:
        model = Student
        fields = [
            'user',
            'student_number',
            'first_name',
            'last_name',
            'email'
        ]

class CourseForm(forms.ModelForm):
    class Meta:
        model = Course
        fields = [
            'course_code',
            'course_name',
            'semester'
        ]
class ProgramOutcomeForm(forms.ModelForm):
    class Meta:
        model = ProgramOutcome
        fields = [
            'code',
            'description'
        ]



class LearningOutcomeForm(forms.ModelForm):

    def __init__(self, *args, **kwargs):
        user = kwargs.pop('user', None)
        super().__init__(*args, **kwargs)

        if (
            user
            and has_role(user, INSTRUCTOR)
            and not has_role(user, ADMIN, DEPARTMENT_HEAD)
        ):
            self.fields['course'].queryset = Course.objects.filter(
                instructors=user
            )

    class Meta:
        model = LearningOutcome
        fields = [
            'course',
            'code',
            'description'
        ]

    def clean(self):
        cleaned_data = super().clean()
        course = cleaned_data.get("course")
        code = cleaned_data.get("code")

        if (
            self.instance.pk
            and course is not None
            and course.pk != self.instance.course_id
        ):
            if AssessmentLearningOutcome.objects.filter(
                learning_outcome=self.instance
            ).exists():
                raise ValidationError(
                    _(
                        "This learning outcome cannot be moved to another "
                        "course while assessment mappings exist."
                    )
                )

        if course is not None and code:
            duplicate = LearningOutcome.objects.filter(
                course=course,
                code=code,
            )
            if self.instance.pk:
                duplicate = duplicate.exclude(pk=self.instance.pk)
            if duplicate.exists():
                raise ValidationError(
                    _(
                        "This course already has a learning outcome "
                        "with that code."
                    )
                )

        return cleaned_data

class AssessmentForm(forms.ModelForm):

    def __init__(self, *args, **kwargs):
        user = kwargs.pop('user', None)
        super().__init__(*args, **kwargs)

        if (
            user
            and has_role(user, INSTRUCTOR)
            and not has_role(user, ADMIN, DEPARTMENT_HEAD)
        ):
            self.fields['course'].queryset = Course.objects.filter(
                instructors=user
            )

    class Meta:
        model = Assessment
        fields = ['course', 'name', 'weight']

    def clean(self):
        cleaned_data = super().clean()

        course = cleaned_data.get('course')
        weight = cleaned_data.get('weight')

        if course is not None and weight is not None:
            existing = Assessment.objects.filter(course=course)

            if self.instance.pk:
                existing = existing.exclude(pk=self.instance.pk)

            current_total = sum(
                existing.values_list('weight', flat=True)
            )

            if current_total + weight > 100.000001:
                raise ValidationError(
                    _(
                        "The total assessment weight for this course "
                        "cannot exceed 100%."
                    )
                )

        if (
            self.instance.pk
            and course is not None
            and course.pk != self.instance.course_id
        ):
            if Grade.objects.filter(assessment=self.instance).exists():
                raise ValidationError(
                    _(
                        "This assessment cannot be moved to another "
                        "course while grades exist."
                    )
                )
            if AssessmentLearningOutcome.objects.filter(
                assessment=self.instance
            ).exists():
                raise ValidationError(
                    _(
                        "This assessment cannot be moved to another "
                        "course while learning outcome mappings exist."
                    )
                )

        return cleaned_data


class GradeForm(forms.ModelForm):

    def __init__(self, *args, **kwargs):
        user = kwargs.pop('user', None)
        super().__init__(*args, **kwargs)

        if (
            user
            and has_role(user, INSTRUCTOR)
            and not has_role(user, ADMIN, DEPARTMENT_HEAD)
        ):
            assigned_courses = Course.objects.filter(
                instructors=user
            )

            self.fields['enrollment'].queryset = Enrollment.objects.filter(
                course__in=assigned_courses
            )

            self.fields['assessment'].queryset = Assessment.objects.filter(
                course__in=assigned_courses
            )

    class Meta:
        model = Grade
        fields = ['enrollment', 'assessment', 'score']

    def clean(self):
        cleaned_data = super().clean()

        enrollment = cleaned_data.get('enrollment')
        assessment = cleaned_data.get('assessment')

        if enrollment and assessment:
            if enrollment.course_id != assessment.course_id:
                raise ValidationError(
                    _("The assessment and student enrollment must belong to the same course.")
                )

        return cleaned_data

    def clean_score(self):
        score = self.cleaned_data.get("score")
        if score is not None and not math.isfinite(score):
            raise ValidationError(
                _("Score must be a finite number between 0 and 100.")
            )
        return score


class AssessmentLearningOutcomeForm(forms.ModelForm):
    class Meta:
        model = AssessmentLearningOutcome
        fields = ['assessment', 'learning_outcome', 'weight']

    def clean(self):
        cleaned_data = super().clean()

        assessment = cleaned_data.get('assessment')
        learning_outcome = cleaned_data.get('learning_outcome')

        if assessment and learning_outcome:

            if assessment.course_id != learning_outcome.course_id:
                raise ValidationError(
                    _("Assessment and Learning Outcome must belong to the same course.")
                )

            existing_mapping = AssessmentLearningOutcome.objects.filter(
                assessment=assessment,
                learning_outcome=learning_outcome
            ).exclude(pk=self.instance.pk)

            if existing_mapping.exists():
                raise ValidationError(
                    _("This Assessment and Learning Outcome relationship already exists.")
                )

        return cleaned_data

class EnrollmentForm(forms.ModelForm):
    class Meta:
        model = Enrollment
        fields = ['student', 'course']

    def clean(self):
        cleaned_data = super().clean()

        student = cleaned_data.get('student')
        course = cleaned_data.get('course')

        if student and course:
            existing = Enrollment.objects.filter(
                student=student,
                course=course
            )

            if self.instance.pk:
                existing = existing.exclude(pk=self.instance.pk)

            if existing.exists():
                raise forms.ValidationError(
                    _("This student is already enrolled in this course.")
                )

        if self.instance.pk and student and course:
            student_changed = student.pk != self.instance.student_id
            course_changed = course.pk != self.instance.course_id
            if (
                (student_changed or course_changed)
                and Grade.objects.filter(enrollment=self.instance).exists()
            ):
                raise ValidationError(
                    _(
                        "This enrollment cannot be reassigned while "
                        "grades exist."
                    )
                )

        return cleaned_data

class LearningOutcomeProgramOutcomeForm(forms.ModelForm):
    class Meta:
        model = LearningOutcomeProgramOutcome
        fields = [
            'learning_outcome',
            'program_outcome',
            'weight'
        ]



MAX_CSV_SIZE = 2 * 1024 * 1024


class GradeCSVUploadForm(forms.Form):
    assessment = forms.ModelChoiceField(
        queryset=Assessment.objects.select_related('course'),
        label=_("Assessment"),
        help_text=_("Grades in the file will be saved for this assessment.")
    )
    csv_file = forms.FileField(
        label=_("CSV file"),
        help_text=_("Columns: student_number,score")
    )

    def clean_csv_file(self):
        csv_file = self.cleaned_data['csv_file']

        if not csv_file.name.lower().endswith('.csv'):
            raise ValidationError(_("Please upload a .csv file."))

        if csv_file.size > MAX_CSV_SIZE:
            raise ValidationError(
                _("The CSV file must be no larger than 2 MB.")
            )

        return csv_file
    
class ProgramOutcomePDFUploadForm(forms.Form):

    pdf_file = forms.FileField(
        label=_("PDF file"),
        help_text=_("Select a PDF file (maximum 5 MB)."),
        widget=forms.ClearableFileInput(
            attrs={"accept": ".pdf,application/pdf"}
        )
    )

    def clean_pdf_file(self):

        pdf_file = self.cleaned_data["pdf_file"]

        if not pdf_file.name.lower().endswith(".pdf"):
            raise ValidationError(
                _("Please upload a .pdf file.")
            )

        if pdf_file.size > MAX_PDF_SIZE:
            raise ValidationError(
                _("The PDF must be no larger than 5 MB.")
            )

        return pdf_file
    
    
