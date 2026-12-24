
from functools import wraps

from django.core.exceptions import PermissionDenied


ADMIN = "Admin"
INSTRUCTOR = "Instructor"
STUDENT = "Student"
DEPARTMENT_HEAD = "Department Head"
VIEWER = "Viewer"


def has_role(user, *roles):
    """Check whether the user belongs to at least one specified role."""
    if not user.is_authenticated:
        return False

    if user.is_superuser and ADMIN in roles:
        return True

    return user.groups.filter(name__in=roles).exists()


def role_required(*roles):
    """Restrict a view to users who have one of the specified roles."""

    def decorator(view_func):

        @wraps(view_func)
        def wrapper(request, *args, **kwargs):
            if not has_role(request.user, *roles):
                raise PermissionDenied

            return view_func(request, *args, **kwargs)

        return wrapper

    return decorator


def is_assigned_instructor(user, course):
    """Check whether an instructor is assigned to a course."""
    return (
        has_role(user, INSTRUCTOR)
        and course.instructors.filter(pk=user.pk).exists()
    )


def is_course_scoped_instructor(user):
    """Instructors without a broader staff or viewer role see assigned courses only."""
    return (
        has_role(user, INSTRUCTOR)
        and not has_role(user, ADMIN, DEPARTMENT_HEAD, VIEWER)
    )
