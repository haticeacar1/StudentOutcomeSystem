
import math

from django.db import models
from django.core.exceptions import ValidationError
from django.core.validators import MinValueValidator, MaxValueValidator
from django.utils.translation import gettext_lazy as _
from django.conf import settings


def validate_finite_score(value):
    try:
        numeric_value = float(value)
    except (TypeError, ValueError) as exc:
        raise ValidationError(
            _("Score must be a finite number between 0 and 100.")
        ) from exc

    if not math.isfinite(numeric_value):
        raise ValidationError(
            _("Score must be a finite number between 0 and 100.")
        )

# STUDENT
class Student(models.Model):
    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="student_profile",
        verbose_name=_("user"),
    )

    student_number = models.CharField(_("student number"), max_length=20, unique=True)
    first_name = models.CharField(_("first name"), max_length=100)
    last_name = models.CharField(_("last name"), max_length=100)
    email = models.EmailField(_("email"), unique=True)

    class Meta:
        verbose_name = _("student")
        verbose_name_plural = _("students")

    def __str__(self):
        return f"{self.first_name} {self.last_name}"

# COURSE
class Course(models.Model):
    course_code = models.CharField(_("course code"), max_length=20, unique=True)
    course_name = models.CharField(_("course name"), max_length=200)
    semester = models.CharField(_("semester"), max_length=50)
    instructors = models.ManyToManyField(
        settings.AUTH_USER_MODEL,
        blank=True,
        related_name="assigned_courses",
        verbose_name=_("instructors"),
    )

    class Meta:
        verbose_name = _("course")
        verbose_name_plural = _("courses")

    def __str__(self):
        return f"{self.course_code} - {self.course_name}"


# PROGRAM OUTCOME
class ProgramOutcome(models.Model):
    code = models.PositiveSmallIntegerField(_("code"), unique=True)
    description = models.TextField(_("description"))

    class Meta:
        verbose_name = _("program outcome")
        verbose_name_plural = _("program outcomes")

    def __str__(self):
        return f"PO{self.code}"


# LEARNING OUTCOME
class LearningOutcome(models.Model):
    course = models.ForeignKey(
        Course,
        on_delete=models.CASCADE,
        related_name="learning_outcomes",
        verbose_name=_("course")
    )
    code = models.CharField(_("code"), max_length=20)
    description = models.TextField(_("description"))

    class Meta:
        verbose_name = _("learning outcome")
        verbose_name_plural = _("learning outcomes")
        constraints = [
            models.UniqueConstraint(
                fields=["course", "code"],
                name="unique_course_learning_outcome"
            )
        ]

    def __str__(self):
        return f"{self.course.course_code} - {self.code}"


# LEARNING OUTCOME - PROGRAM OUTCOME RELATIONSHIP
class LearningOutcomeProgramOutcome(models.Model):
    learning_outcome = models.ForeignKey(
        LearningOutcome,
        on_delete=models.CASCADE,
        verbose_name=_("learning outcome")
    )
    program_outcome = models.ForeignKey(
        ProgramOutcome,
        on_delete=models.CASCADE,
        verbose_name=_("program outcome")
    )
    weight = models.PositiveSmallIntegerField(
        _("weight"),
        validators=[MinValueValidator(1), MaxValueValidator(5)]
    )

    class Meta:
        verbose_name = _("LO–PO mapping")
        verbose_name_plural = _("LO–PO mappings")
        constraints = [
            models.UniqueConstraint(
                fields=["learning_outcome", "program_outcome"],
                name="unique_lo_po_mapping"
            )
        ]

        indexes = [
            models.Index(
                fields=["program_outcome", "learning_outcome"],
                name="po_lo_lookup_idx"
            )
        ]


# ENROLLMENT
class Enrollment(models.Model):
    student = models.ForeignKey(
        Student,
        on_delete=models.CASCADE,
        verbose_name=_("student")
    )
    course = models.ForeignKey(
        Course,
        on_delete=models.CASCADE,
        verbose_name=_("course")
    )

    class Meta:
        verbose_name = _("enrollment")
        verbose_name_plural = _("enrollments")
        constraints = [
            models.UniqueConstraint(
                fields=["student", "course"],
                name="unique_student_course"
            )
        ]

    def __str__(self):
        return f"{self.student} - {self.course}"


# ASSESSMENT (MIDTERM, FINAL, PROJECT)
class Assessment(models.Model):
    course = models.ForeignKey(
        Course,
        on_delete=models.CASCADE,
        verbose_name=_("course")
    )
    name = models.CharField(_("name"), max_length=100)
    weight = models.FloatField(
        _("weight"),
        default=0.0,
        validators=[
            MinValueValidator(0),
            MaxValueValidator(100)
        ]
    )

    class Meta:
        verbose_name = _("assessment")
        verbose_name_plural = _("assessments")

    def __str__(self):
        return f"{self.course.course_code} - {self.name}"


# STUDENT GRADE
class Grade(models.Model):
    enrollment = models.ForeignKey(
        Enrollment,
        on_delete=models.CASCADE,
        verbose_name=_("enrollment")
    )
    assessment = models.ForeignKey(
        Assessment,
        on_delete=models.CASCADE,
        verbose_name=_("assessment")
    )
    score = models.FloatField(
        _("score"),
        validators=[
            MinValueValidator(0),
            MaxValueValidator(100),
            validate_finite_score,
        ]
    )

    class Meta:
        verbose_name = _("grade")
        verbose_name_plural = _("grades")
        constraints = [
            models.UniqueConstraint(
                fields=["enrollment", "assessment"],
                name="unique_enrollment_assessment"
            )
        ]


# ASSESSMENT - LEARNING OUTCOME RELATIONSHIP
class AssessmentLearningOutcome(models.Model):
    assessment = models.ForeignKey(
        Assessment,
        on_delete=models.CASCADE,
        verbose_name=_("assessment")
    )
    learning_outcome = models.ForeignKey(
        LearningOutcome,
        on_delete=models.CASCADE,
        verbose_name=_("learning outcome")
    )
    weight = models.FloatField(
        _("weight"),
        validators=[MinValueValidator(0), MaxValueValidator(1)]
    )

    class Meta:
        verbose_name = _("assessment–LO mapping")
        verbose_name_plural = _("assessment–LO mappings")
        constraints = [
            models.UniqueConstraint(
                fields=["assessment", "learning_outcome"],
                name="unique_assessment_lo"
            )
        ]
