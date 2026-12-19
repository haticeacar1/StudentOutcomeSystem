from .permissions import (
    has_role,
    ADMIN,
    INSTRUCTOR,
    STUDENT,
    DEPARTMENT_HEAD,
    VIEWER,
)


def role_flags(request):
    user = request.user

    is_admin = user.is_authenticated and (
        user.is_superuser or has_role(user, ADMIN)
    )

    return {
        'is_admin': is_admin,
        'is_instructor': has_role(user, INSTRUCTOR),
        'is_student': has_role(user, STUDENT),
        'is_department_head': has_role(user, DEPARTMENT_HEAD),
        'is_viewer': has_role(user, VIEWER),
    }
