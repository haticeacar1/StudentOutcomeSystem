
from django.contrib import admin
from .models import (
    Student,
    Course,
    ProgramOutcome,
    LearningOutcome,
    LearningOutcomeProgramOutcome,
    Enrollment,
    Assessment,
    Grade,
    AssessmentLearningOutcome,
)

admin.site.register(Student)
admin.site.register(Course)
admin.site.register(ProgramOutcome)
admin.site.register(LearningOutcome)
admin.site.register(LearningOutcomeProgramOutcome)
admin.site.register(Enrollment)
admin.site.register(Assessment)
admin.site.register(Grade)
admin.site.register(AssessmentLearningOutcome)

