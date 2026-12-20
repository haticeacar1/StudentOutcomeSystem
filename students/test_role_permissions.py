
from django.test import TestCase
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.urls import reverse

from .models import Student, Course, Enrollment, Assessment, Grade


User = get_user_model()


class RolePermissionTests(TestCase):

    @classmethod
    def setUpTestData(cls):
        # Rolleri oluştur
        role_names = [
            "Admin",
            "Instructor",
            "Student",
            "Department Head",
            "Viewer",
        ]

        cls.groups = {}
        for role_name in role_names:
            group, _ = Group.objects.get_or_create(name=role_name)
            cls.groups[role_name] = group

        # Kullanıcıları oluştur
        cls.student_user = User.objects.create_user(
            username="student_test",
            password="testpass123"
        )
        cls.other_student_user = User.objects.create_user(
            username="other_student",
            password="testpass123"
        )
        cls.instructor_user = User.objects.create_user(
            username="instructor_test",
            password="testpass123"
        )
        cls.department_head_user = User.objects.create_user(
            username="department_head_test",
            password="testpass123"
        )
        cls.viewer_user = User.objects.create_user(
            username="viewer_test",
            password="testpass123"
        )

        # Rolleri kullanıcılara ata
        cls.student_user.groups.add(cls.groups["Student"])
        cls.other_student_user.groups.add(cls.groups["Student"])
        cls.instructor_user.groups.add(cls.groups["Instructor"])
        cls.department_head_user.groups.add(
            cls.groups["Department Head"]
        )
        cls.viewer_user.groups.add(cls.groups["Viewer"])

        cls.admin_user = User.objects.create_user(
            username="admin_test",
            password="testpass123"
        )
        cls.admin_user.groups.add(cls.groups["Admin"])

        # Öğrenci kayıtları
        cls.student = Student.objects.create(
            user=cls.student_user,
            student_number="TEST1001",
            first_name="Test",
            last_name="Student",
            email="student_test@example.com"
        )

        cls.other_student = Student.objects.create(
            user=cls.other_student_user,
            student_number="TEST1002",
            first_name="Other",
            last_name="Student",
            email="other_student@example.com"
        )

        # Dersler
        cls.course_a = Course.objects.create(
            course_code="TEST101",
            course_name="Test Course A",
            semester="Fall"
        )

        cls.course_b = Course.objects.create(
            course_code="TEST102",
            course_name="Test Course B",
            semester="Fall"
        )

        # Öğretim görevlisi yalnızca A dersine atanır
        cls.course_a.instructors.add(cls.instructor_user)

        # Ders kayıtları
        cls.enrollment_a = Enrollment.objects.create(
            student=cls.student,
            course=cls.course_a
        )

        cls.enrollment_b = Enrollment.objects.create(
            student=cls.other_student,
            course=cls.course_b
        )

        # Değerlendirmeler
        cls.assessment_a = Assessment.objects.create(
            course=cls.course_a,
            name="Midterm A",
            weight=40
        )

        cls.assessment_b = Assessment.objects.create(
            course=cls.course_b,
            name="Midterm B",
            weight=40
        )

        # Notlar
        cls.grade_a = Grade.objects.create(
            enrollment=cls.enrollment_a,
            assessment=cls.assessment_a,
            score=85
        )

        cls.grade_b = Grade.objects.create(
            enrollment=cls.enrollment_b,
            assessment=cls.assessment_b,
            score=90
        )

    def test_student_sees_only_own_student_record(self):
        self.client.force_login(self.student_user)

        response = self.client.get(reverse("student_list"))

        self.assertEqual(response.status_code, 200)

        students = response.context["students"]

        self.assertEqual(list(students), [self.student])

    def test_student_sees_only_enrolled_courses(self):
        self.client.force_login(self.student_user)

        response = self.client.get(reverse("course_list"))

        self.assertEqual(response.status_code, 200)

        courses = response.context["courses"]

        self.assertEqual(list(courses), [self.course_a])

    def test_student_sees_only_own_grades(self):
        self.client.force_login(self.student_user)

        response = self.client.get(reverse("grade_list"))

        self.assertEqual(response.status_code, 200)

        grades = response.context["grades"]

        self.assertEqual(list(grades), [self.grade_a])

    def test_student_performance_results_are_limited_to_own_enrollments(self):
        self.client.force_login(self.student_user)

        response = self.client.get(reverse("performance_results"))

        self.assertEqual(response.status_code, 200)

        enrollments = response.context["enrollments"]

        self.assertEqual(
            list(enrollments),
            [self.enrollment_a]
        )

    def test_instructor_sees_only_assigned_course_grades(self):
        self.client.force_login(self.instructor_user)

        response = self.client.get(reverse("grade_list"))

        self.assertEqual(response.status_code, 200)

        grades = response.context["grades"]

        self.assertEqual(list(grades), [self.grade_a])

    def test_instructor_cannot_edit_unassigned_course_grade(self):
        self.client.force_login(self.instructor_user)

        response = self.client.get(
            reverse("grade_edit", args=[self.grade_b.pk])
        )

        self.assertEqual(response.status_code, 403)

    def test_instructor_cannot_create_assessment(self):
        self.client.force_login(self.instructor_user)

        response = self.client.get(
            reverse("assessment_create")
        )

        self.assertEqual(response.status_code, 403)

    def test_student_cannot_create_student_record(self):
        self.client.force_login(self.student_user)

        response = self.client.get(
            reverse("student_create")
        )

        self.assertEqual(response.status_code, 403)

    def test_student_cannot_create_grade(self):
        self.client.force_login(self.student_user)

        response = self.client.get(
            reverse("grade_create")
        )

        self.assertEqual(response.status_code, 403)

    def test_viewer_cannot_create_grade(self):
        self.client.force_login(self.viewer_user)

        response = self.client.get(
            reverse("grade_create")
        )

        self.assertEqual(response.status_code, 403)

    def test_viewer_cannot_create_assessment(self):
        self.client.force_login(self.viewer_user)

        response = self.client.get(
            reverse("assessment_create")
        )

        self.assertEqual(response.status_code, 403)

    def test_department_head_can_access_assessment_creation(self):
        self.client.force_login(self.department_head_user)

        response = self.client.get(
            reverse("assessment_create")
        )

        self.assertEqual(response.status_code, 200)

    def test_authorized_users_see_bulk_grade_import_panel(self):
        for user in (self.admin_user, self.instructor_user):
            with self.subTest(username=user.username):
                self.client.force_login(user)

                response = self.client.get(reverse("grade_list"))

                self.assertEqual(response.status_code, 200)
                self.assertContains(response, "Bulk Grade Import")
                self.assertContains(response, "Import CSV")
                self.assertContains(response, 'class="table-container csv-import-card"')

    def test_unauthorized_users_do_not_see_bulk_grade_import_panel(self):
        for user in (
            self.student_user,
            self.department_head_user,
            self.viewer_user,
        ):
            with self.subTest(username=user.username):
                self.client.force_login(user)

                response = self.client.get(reverse("grade_list"))

                self.assertEqual(response.status_code, 200)
                self.assertNotContains(response, "Bulk Grade Import")
                self.assertNotContains(response, "Import CSV")
                self.assertNotContains(response, "csv-import-card")
                self.assertNotContains(response, reverse("grade_csv_upload"))

    def test_authorized_users_can_open_csv_upload_endpoint(self):
        for user in (self.admin_user, self.instructor_user):
            with self.subTest(username=user.username):
                self.client.force_login(user)

                response = self.client.get(reverse("grade_csv_upload"))

                self.assertEqual(response.status_code, 200)

    def test_unauthorized_users_cannot_access_csv_upload_endpoint(self):
        for user in (
            self.student_user,
            self.department_head_user,
            self.viewer_user,
        ):
            with self.subTest(username=user.username):
                self.client.force_login(user)

                get_response = self.client.get(reverse("grade_csv_upload"))
                post_response = self.client.post(reverse("grade_csv_upload"), {})

                self.assertEqual(get_response.status_code, 403)
                self.assertEqual(post_response.status_code, 403)
