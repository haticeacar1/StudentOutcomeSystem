from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.test import TestCase
from django.urls import reverse

from .models import Course, Enrollment, Student


User = get_user_model()


class RoleBasedLoginTests(TestCase):

    @classmethod
    def setUpTestData(cls):
        role_names = [
            "Admin",
            "Instructor",
            "Student",
            "Department Head",
            "Viewer",
        ]
        cls.groups = {
            name: Group.objects.get_or_create(name=name)[0]
            for name in role_names
        }

        cls.password = "TestPassword123!"
        cls.users = {}
        for username, role in [
            ("login_admin", "Admin"),
            ("login_instructor", "Instructor"),
            ("login_student", "Student"),
            ("login_head", "Department Head"),
            ("login_viewer", "Viewer"),
        ]:
            user = User.objects.create_user(
                username=username,
                password=cls.password
            )
            user.groups.add(cls.groups[role])
            cls.users[role] = user

        cls.superuser = User.objects.create_superuser(
            username="login_superuser",
            password=cls.password,
            email="superuser.login@example.com"
        )

        cls.student = Student.objects.create(
            user=cls.users["Student"],
            student_number="LG1001",
            first_name="Login",
            last_name="Student",
            email="login.student@example.com"
        )
        cls.course = Course.objects.create(
            course_code="LG101",
            course_name="Login Course",
            semester="Fall 2026"
        )
        Enrollment.objects.create(
            student=cls.student,
            course=cls.course
        )

    def _post_login(self, username, password, login_role=None):
        payload = {
            "username": username,
            "password": password,
        }
        if login_role is not None:
            payload["login_role"] = login_role
        return self.client.post(reverse("login"), payload)

    def test_login_page_shows_role_selector(self):
        response = self.client.get(reverse("login"))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Student")
        self.assertContains(response, "Instructor")
        self.assertContains(response, "Department Head")
        self.assertContains(response, "Admin or Viewer sign in")
        self.assertContains(response, "students/login.css")
        self.assertContains(response, "login-role-card")
        self.assertContains(response, 'name="login_role"')
        self.assertContains(response, 'value="student"')
        self.assertContains(response, 'value="instructor"')
        self.assertContains(response, 'value="department_head"')
        self.assertContains(response, 'name="username"')
        self.assertContains(response, 'name="password"')
        self.assertContains(response, "csrfmiddlewaretoken")

    def test_successful_login_for_each_primary_role(self):
        cases = [
            ("login_student", "student"),
            ("login_instructor", "instructor"),
            ("login_head", "department_head"),
        ]

        for username, login_role in cases:
            with self.subTest(username=username, login_role=login_role):
                self.client.logout()
                response = self._post_login(
                    username,
                    self.password,
                    login_role
                )
                self.assertRedirects(response, reverse("dashboard"))
                self.assertIn("_auth_user_id", self.client.session)

    def test_admin_and_viewer_can_use_secondary_login(self):
        for username in ("login_admin", "login_viewer", "login_superuser"):
            with self.subTest(username=username):
                self.client.logout()
                response = self._post_login(
                    username,
                    self.password,
                    "admin"
                )
                self.assertRedirects(response, reverse("dashboard"))
                self.assertIn("_auth_user_id", self.client.session)

    def test_student_cannot_login_as_instructor_or_department_head(self):
        for login_role in ("instructor", "department_head", "admin"):
            with self.subTest(login_role=login_role):
                response = self._post_login(
                    "login_student",
                    self.password,
                    login_role
                )
                self.assertEqual(response.status_code, 200)
                self.assertNotIn("_auth_user_id", self.client.session)
                self.assertContains(
                    response,
                    "Your account is not authorized for the selected login role."
                )

    def test_role_mismatch_is_rejected_for_all_primary_roles(self):
        mismatches = [
            ("login_instructor", "student"),
            ("login_instructor", "department_head"),
            ("login_head", "student"),
            ("login_head", "instructor"),
            ("login_student", "instructor"),
            ("login_admin", "student"),
            ("login_viewer", "instructor"),
        ]

        for username, login_role in mismatches:
            with self.subTest(username=username, login_role=login_role):
                response = self._post_login(
                    username,
                    self.password,
                    login_role
                )
                self.assertEqual(response.status_code, 200)
                self.assertNotIn("_auth_user_id", self.client.session)
                self.assertContains(
                    response,
                    "Your account is not authorized for the selected login role. Please select the correct role."
                )

    def test_invalid_credentials_do_not_disclose_roles(self):
        response = self._post_login(
            "login_student",
            "wrong-password",
            "instructor"
        )

        self.assertEqual(response.status_code, 200)
        self.assertNotIn("_auth_user_id", self.client.session)
        self.assertContains(
            response,
            "Invalid username or password. Please try again."
        )
        self.assertNotContains(
            response,
            "Your account is not authorized for the selected login role."
        )
        self.assertEqual(response.context["selected_login_role"], "instructor")
        self.assertContains(response, "Instructor Login")

    def test_valid_credentials_without_role_are_rejected(self):
        response = self._post_login("login_student", self.password)

        self.assertEqual(response.status_code, 200)
        self.assertNotIn("_auth_user_id", self.client.session)
        self.assertContains(response, "Please select a login role.")

    def test_login_does_not_change_user_roles(self):
        user = self.users["Student"]
        original_groups = set(user.groups.values_list("name", flat=True))

        self._post_login("login_student", self.password, "instructor")
        user.refresh_from_db()

        self.assertEqual(
            set(user.groups.values_list("name", flat=True)),
            original_groups
        )
        self.assertFalse(user.groups.filter(name="Instructor").exists())

    def test_unauthorized_requests_still_require_login(self):
        response = self.client.get(reverse("dashboard"))
        self.assertRedirects(response, reverse("login") + "?next=/")

        grades = self.client.get(reverse("grade_list"))
        self.assertEqual(grades.status_code, 302)
        self.assertIn("/login/", grades.url)

    def test_logout_still_ends_the_session(self):
        self._post_login("login_instructor", self.password, "instructor")
        self.assertIn("_auth_user_id", self.client.session)

        response = self.client.post(reverse("logout"))
        self.assertRedirects(response, reverse("login"))
        self.assertNotIn("_auth_user_id", self.client.session)

    def test_role_login_page_is_translated(self):
        self.client.post(
            reverse("set_language"),
            {"language": "tr", "next": reverse("login")}
        )

        page = self.client.get(reverse("login"))
        self.assertContains(page, "Öğrenci")
        self.assertContains(page, "Öğretim Elemanı")
        self.assertContains(page, "Bölüm Başkanı")
        self.assertContains(page, "Yönetici veya İzleyici girişi")
        self.assertContains(page, "Tekrar hoş geldiniz")

        mismatch = self._post_login(
            "login_student",
            self.password,
            "instructor"
        )
        self.assertContains(
            mismatch,
            "Hesabınız seçilen giriş rolü için yetkili değil. Lütfen doğru rolü seçin."
        )
        self.assertContains(mismatch, "Öğretim Elemanı Girişi")
