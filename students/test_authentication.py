from django.test import TestCase
from django.contrib.auth.models import User, Group
from django.urls import reverse


class AuthenticationTests(TestCase):

    def setUp(self):
        self.user = User.objects.create_user(
            username="auth_test_user",
            password="TestPassword123!"
        )

        viewer_group = Group.objects.get(name="Viewer")
        self.user.groups.add(viewer_group)

    def test_successful_login(self):
        response = self.client.post(
            reverse("login"),
            {
                "username": "auth_test_user",
                "password": "TestPassword123!",
                "login_role": "admin",
            }
        )

        self.assertRedirects(response, reverse("dashboard"))
        self.assertIn("_auth_user_id", self.client.session)

    def test_invalid_password(self):
        response = self.client.post(
            reverse("login"),
            {
                "username": "auth_test_user",
                "password": "wrongpassword"
            }
        )

        self.assertEqual(response.status_code, 200)
        self.assertNotIn("_auth_user_id", self.client.session)

    def test_logout(self):
        self.client.force_login(self.user)

        response = self.client.post(reverse("logout"))

        self.assertRedirects(response, reverse("login"))
        self.assertNotIn("_auth_user_id", self.client.session)

    def test_dashboard_requires_login(self):
        response = self.client.get(reverse("dashboard"))

        self.assertRedirects(
            response,
            reverse("login") + "?next=/"
        )

    def test_authenticated_dashboard_access(self):
        self.client.force_login(self.user)

        response = self.client.get(reverse("dashboard"))

        self.assertEqual(response.status_code, 200)

    def test_roles_exist(self):
        for role in ["Admin", "Instructor", "Viewer"]:
            self.assertTrue(
                Group.objects.filter(name=role).exists()
            )

    def test_role_assignment(self):
        role = Group.objects.get(name="Instructor")
        self.user.groups.add(role)

        self.assertTrue(
            self.user.groups.filter(name="Instructor").exists()
        )