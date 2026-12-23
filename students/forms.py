from django import forms
from django.core.exceptions import ValidationError
from django.utils.translation import gettext_lazy as _
from .pdf_import import MAX_PDF_SIZE

from .permissions import ADMIN, INSTRUCTOR, DEPARTMENT_HEAD, has_role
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
                    "The total assessment weight for this course "
                    "cannot exceed 100%."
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

        return cleaned_data

class LearningOutcomeProgramOutcomeForm(forms.ModelForm):
    class Meta:
        model = LearningOutcomeProgramOutcome
        fields = [
            'learning_outcome',
            'program_outcome',
            'weight'
        ]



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
    
    
