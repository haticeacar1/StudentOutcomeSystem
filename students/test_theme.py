from pathlib import Path

from django.conf import settings
from django.contrib.auth.models import Group, User
from django.test import TestCase
from django.urls import reverse


class ThemeSupportTests(TestCase):

    @classmethod
    def setUpTestData(cls):
        admin_group = Group.objects.get_or_create(name="Admin")[0]
        cls.user = User.objects.create_user(
            username="theme_admin",
            password="TestPassword123!",
        )
        cls.user.groups.add(admin_group)

    def test_login_page_includes_theme_toggle_and_boot_script(self):
        response = self.client.get(reverse("login"))

        self.assertContains(response, 'data-theme-toggle')
        self.assertContains(response, 'localStorage.getItem("sos-theme")')
        self.assertContains(response, 'sos-theme')
        self.assertContains(response, "Switch to dark mode")
        self.assertContains(response, 'class="login-top-controls"')
        self.assertContains(response, 'class="lang-switch login-lang-switch"')
        self.assertContains(response, "students/app.css?v=theme")

    def test_authenticated_pages_include_theme_toggle(self):
        self.client.force_login(self.user)
        response = self.client.get(reverse("dashboard"))

        self.assertContains(response, 'data-theme-toggle')
        self.assertContains(response, 'localStorage.getItem("sos-theme")')
        self.assertContains(response, "Switch to dark mode")
        self.assertContains(response, 'class="lang-switch"')

    def test_theme_boot_defaults_to_light(self):
        response = self.client.get(reverse("login"))
        content = response.content.decode()

        self.assertIn('var theme = "light";', content)
        self.assertIn('stored === "dark" || stored === "light"', content)
        self.assertLess(
            content.find('localStorage.getItem("sos-theme")'),
            content.find("students/app.css"),
        )

    def test_theme_toggle_labels_are_translated(self):
        self.client.post(reverse("set_language"), {
            "language": "tr",
            "next": reverse("login"),
        })
        response = self.client.get(reverse("login"))

        self.assertContains(response, "Koyu moda geç")
        self.assertContains(response, 'data-label-light="Açık moda geç"')

    def test_theme_stylesheets_define_dark_palette(self):
        css_path = Path(settings.BASE_DIR) / "students" / "static" / "students" / "app.css"
        css = css_path.read_text()

        self.assertIn('html[data-theme="dark"]', css)
        self.assertIn("--background: #0f172a;", css)
        self.assertIn("--surface: #1e293b;", css)
        self.assertIn("--text: #f1f5f9;", css)
        self.assertIn("--muted: #94a3b8;", css)
        self.assertIn("--border: #334155;", css)
        self.assertIn("--background: #f8fafc;", css)
        self.assertIn("--surface: #ffffff;", css)
