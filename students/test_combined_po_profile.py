from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.test import TestCase
from django.urls import reverse

from .models import (
    Assessment,
    AssessmentLearningOutcome,
    Course,
    Enrollment,
    Grade,
    LearningOutcome,
    LearningOutcomeProgramOutcome,
    ProgramOutcome,
    Student,
)
from .services import (
    calculate_combined_po_score,
    calculate_lo_score,
    calculate_po_score,
    get_combined_po_profile,
)


User = get_user_model()


class CombinedPOCalculationTests(TestCase):

    def setUp(self):
        self.student = Student.objects.create(
            student_number="CPO1001",
            first_name="Combined",
            last_name="Student",
            email="combined.student@example.com"
        )
        self.other_student = Student.objects.create(
            student_number="CPO1002",
            first_name="Other",
            last_name="Student",
            email="combined.other@example.com"
        )

        self.course_a = Course.objects.create(
            course_code="CPO101",
            course_name="Course A",
            semester="Fall"
        )
        self.course_b = Course.objects.create(
            course_code="CPO102",
            course_name="Course B",
            semester="Spring"
        )

        self.po1 = ProgramOutcome.objects.create(
            code=1,
            description="Engineering knowledge"
        )
        self.po2 = ProgramOutcome.objects.create(
            code=2,
            description="Problem analysis"
        )
        self.unmapped_po = ProgramOutcome.objects.create(
            code=3,
            description="Unmapped outcome"
        )

        self.lo_a = LearningOutcome.objects.create(
            course=self.course_a,
            code="LO1",
            description="Course A outcome"
        )
        self.lo_b = LearningOutcome.objects.create(
            course=self.course_b,
            code="LO1",
            description="Course B outcome"
        )

        LearningOutcomeProgramOutcome.objects.create(
            learning_outcome=self.lo_a,
            program_outcome=self.po1,
            weight=3
        )
        LearningOutcomeProgramOutcome.objects.create(
            learning_outcome=self.lo_b,
            program_outcome=self.po1,
            weight=1
        )
        LearningOutcomeProgramOutcome.objects.create(
            learning_outcome=self.lo_a,
            program_outcome=self.po2,
            weight=2
        )

        self.enrollment_a = Enrollment.objects.create(
            student=self.student,
            course=self.course_a
        )
        self.enrollment_b = Enrollment.objects.create(
            student=self.student,
            course=self.course_b
        )

        self.midterm_a = Assessment.objects.create(
            course=self.course_a,
            name="Midterm A",
            weight=60
        )
        self.project_a = Assessment.objects.create(
            course=self.course_a,
            name="Project A",
            weight=40
        )
        self.final_b = Assessment.objects.create(
            course=self.course_b,
            name="Final B",
            weight=100
        )

        AssessmentLearningOutcome.objects.create(
            assessment=self.midterm_a,
            learning_outcome=self.lo_a,
            weight=0.6
        )
        AssessmentLearningOutcome.objects.create(
            assessment=self.project_a,
            learning_outcome=self.lo_a,
            weight=0.4
        )
        AssessmentLearningOutcome.objects.create(
            assessment=self.final_b,
            learning_outcome=self.lo_b,
            weight=1
        )

        Grade.objects.create(
            enrollment=self.enrollment_a,
            assessment=self.midterm_a,
            score=90
        )
        Grade.objects.create(
            enrollment=self.enrollment_a,
            assessment=self.project_a,
            score=80
        )
        Grade.objects.create(
            enrollment=self.enrollment_b,
            assessment=self.final_b,
            score=50
        )

    def test_existing_single_course_calculations_are_preserved(self):
        self.assertEqual(
            calculate_lo_score(self.enrollment_a.id, self.lo_a.id),
            86.0
        )
        self.assertEqual(
            calculate_po_score(self.enrollment_a.id, self.po1.id),
            86.0
        )

    def test_combined_score_uses_weighted_lo_contributions_across_courses(self):
        # Course A LO = 86 with weight 3, Course B LO = 50 with weight 1.
        # (86 * 3 + 50 * 1) / 4 = 77.0
        result = calculate_combined_po_score(self.student.id, self.po1.id)
        self.assertEqual(result, 77.0)

        profile = {
            item["outcome"].id: item
            for item in get_combined_po_profile(self.student)
        }
        self.assertEqual(profile[self.po1.id]["score"], 77.0)
        self.assertEqual(profile[self.po1.id]["contributing_course_count"], 2)
        self.assertEqual(profile[self.po2.id]["score"], 86.0)
        self.assertEqual(profile[self.po2.id]["contributing_course_count"], 1)

    def test_missing_grades_are_excluded_from_combined_score(self):
        Grade.objects.filter(
            enrollment=self.enrollment_b,
            assessment=self.final_b
        ).delete()

        result = calculate_combined_po_score(self.student.id, self.po1.id)
        self.assertEqual(result, 86.0)

        profile = {
            item["outcome"].id: item
            for item in get_combined_po_profile(self.student)
        }
        self.assertEqual(profile[self.po1.id]["contributing_course_count"], 1)

    def test_partial_missing_assessment_still_uses_available_grade(self):
        Grade.objects.filter(
            enrollment=self.enrollment_a,
            assessment=self.project_a
        ).delete()

        # Remaining Course A grade is 90 with the only available mapping.
        # Combined PO1: (90 * 3 + 50 * 1) / 4 = 80.0
        self.assertEqual(
            calculate_lo_score(self.enrollment_a.id, self.lo_a.id),
            90.0
        )
        self.assertEqual(
            calculate_combined_po_score(self.student.id, self.po1.id),
            80.0
        )

    def test_zero_scores_are_preserved(self):
        Grade.objects.filter(enrollment=self.enrollment_a).update(score=0)
        Grade.objects.filter(enrollment=self.enrollment_b).update(score=0)

        self.assertEqual(
            calculate_lo_score(self.enrollment_a.id, self.lo_a.id),
            0.0
        )
        self.assertEqual(
            calculate_combined_po_score(self.student.id, self.po1.id),
            0.0
        )
        self.assertEqual(
            calculate_combined_po_score(self.student.id, self.po2.id),
            0.0
        )

        profile = {
            item["outcome"].id: item
            for item in get_combined_po_profile(self.student)
        }
        self.assertEqual(profile[self.po1.id]["score"], 0.0)
        self.assertIsNotNone(profile[self.po1.id]["score"])
        self.assertEqual(profile[self.po1.id]["contributing_course_count"], 2)

    def test_zero_in_one_course_is_included_with_other_measured_scores(self):
        Grade.objects.filter(enrollment=self.enrollment_b).update(score=0)

        # (86 * 3 + 0 * 1) / 4 = 64.5
        self.assertEqual(
            calculate_combined_po_score(self.student.id, self.po1.id),
            64.5
        )

    def test_no_enrollments_returns_none_for_every_outcome(self):
        result = calculate_combined_po_score(
            self.other_student.id,
            self.po1.id
        )
        self.assertIsNone(result)

        profile = get_combined_po_profile(self.other_student)
        self.assertEqual(len(profile), 3)
        for item in profile:
            self.assertIsNone(item["score"])
            self.assertEqual(item["contributing_course_count"], 0)

    def test_unmapped_outcome_returns_none(self):
        self.assertIsNone(
            calculate_combined_po_score(
                self.student.id,
                self.unmapped_po.id
            )
        )

        profile = {
            item["outcome"].id: item
            for item in get_combined_po_profile(self.student)
        }
        self.assertIsNone(profile[self.unmapped_po.id]["score"])
        self.assertEqual(
            profile[self.unmapped_po.id]["contributing_course_count"],
            0
        )

    def test_profile_lists_every_configured_program_outcome(self):
        profile = get_combined_po_profile(self.student)
        self.assertEqual(
            [item["outcome"].code for item in profile],
            [1, 2, 3]
        )


class CombinedPOProfileAccessTests(TestCase):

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

        cls.admin_user = User.objects.create_user(
            username="cpo_admin",
            password="testpass123"
        )
        cls.student_user = User.objects.create_user(
            username="cpo_student",
            password="testpass123"
        )
        cls.other_student_user = User.objects.create_user(
            username="cpo_other_student",
            password="testpass123"
        )
        cls.instructor_user = User.objects.create_user(
            username="cpo_instructor",
            password="testpass123"
        )
        cls.department_head_user = User.objects.create_user(
            username="cpo_department_head",
            password="testpass123"
        )
        cls.viewer_user = User.objects.create_user(
            username="cpo_viewer",
            password="testpass123"
        )

        cls.admin_user.groups.add(cls.groups["Admin"])
        cls.student_user.groups.add(cls.groups["Student"])
        cls.other_student_user.groups.add(cls.groups["Student"])
        cls.instructor_user.groups.add(cls.groups["Instructor"])
        cls.department_head_user.groups.add(cls.groups["Department Head"])
        cls.viewer_user.groups.add(cls.groups["Viewer"])

        cls.student = Student.objects.create(
            user=cls.student_user,
            student_number="CPO2001",
            first_name="Ada",
            last_name="Yilmaz",
            email="ada.cpo@example.com"
        )
        cls.other_student = Student.objects.create(
            user=cls.other_student_user,
            student_number="CPO2002",
            first_name="Can",
            last_name="Demir",
            email="can.cpo@example.com"
        )

        course = Course.objects.create(
            course_code="CPO201",
            course_name="Profile Course",
            semester="Fall"
        )
        course.instructors.add(cls.instructor_user)

        po = ProgramOutcome.objects.create(
            code=11,
            description="Profile outcome"
        )
        lo = LearningOutcome.objects.create(
            course=course,
            code="LO1",
            description="Profile LO"
        )
        LearningOutcomeProgramOutcome.objects.create(
            learning_outcome=lo,
            program_outcome=po,
            weight=4
        )
        enrollment = Enrollment.objects.create(
            student=cls.student,
            course=course
        )
        assessment = Assessment.objects.create(
            course=course,
            name="Quiz",
            weight=100
        )
        AssessmentLearningOutcome.objects.create(
            assessment=assessment,
            learning_outcome=lo,
            weight=1
        )
        Grade.objects.create(
            enrollment=enrollment,
            assessment=assessment,
            score=0
        )

        cls.po = po

    def test_student_can_view_own_profile(self):
        self.client.force_login(self.student_user)

        response = self.client.get(reverse("combined_po_profile"))

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context["selected_student"], self.student)
        self.assertFalse(response.context["can_select_student"])
        self.assertContains(response, "Combined Student Program Outcome Profile")
        self.assertContains(response, "0.0 / 100")
        self.assertContains(response, "Measured")
        self.assertNotContains(response, 'name="student"')

    def test_student_cannot_open_another_profile_through_query_parameter(self):
        self.client.force_login(self.student_user)

        response = self.client.get(
            reverse("combined_po_profile"),
            {"student": self.other_student.pk}
        )

        self.assertEqual(response.status_code, 403)

    def test_student_cannot_open_another_profile_through_url(self):
        self.client.force_login(self.student_user)

        response = self.client.get(
            reverse(
                "combined_po_profile_student",
                args=[self.other_student.pk]
            )
        )

        self.assertEqual(response.status_code, 403)

    def test_student_can_open_own_profile_url(self):
        self.client.force_login(self.student_user)

        response = self.client.get(
            reverse(
                "combined_po_profile_student",
                args=[self.student.pk]
            )
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context["selected_student"], self.student)

    def test_admin_can_select_any_student_profile(self):
        self.client.force_login(self.admin_user)

        response = self.client.get(
            reverse("combined_po_profile"),
            {"student": self.other_student.pk}
        )

        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.context["can_select_student"])
        self.assertEqual(
            response.context["selected_student"],
            self.other_student
        )
        self.assertContains(response, "Select Student")
        self.assertContains(response, self.other_student.student_number)

    def test_department_head_can_select_any_student_profile(self):
        self.client.force_login(self.department_head_user)

        response = self.client.get(
            reverse(
                "combined_po_profile_student",
                args=[self.student.pk]
            )
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context["selected_student"], self.student)
        self.assertContains(response, "Select Student")

    def test_instructor_cannot_access_combined_profile(self):
        self.client.force_login(self.instructor_user)

        response = self.client.get(reverse("combined_po_profile"))
        self.assertEqual(response.status_code, 403)

        response = self.client.get(
            reverse("combined_po_profile"),
            {"student": self.student.pk}
        )
        self.assertEqual(response.status_code, 403)

    def test_viewer_cannot_access_combined_profile(self):
        self.client.force_login(self.viewer_user)

        response = self.client.get(reverse("combined_po_profile"))
        self.assertEqual(response.status_code, 403)

        response = self.client.get(
            reverse(
                "combined_po_profile_student",
                args=[self.student.pk]
            )
        )
        self.assertEqual(response.status_code, 403)

    def test_sidebar_link_is_role_aware(self):
        self.client.force_login(self.student_user)
        student_page = self.client.get(reverse("dashboard"))
        self.assertContains(student_page, reverse("combined_po_profile"))

        self.client.force_login(self.admin_user)
        admin_page = self.client.get(reverse("dashboard"))
        self.assertContains(admin_page, reverse("combined_po_profile"))

        self.client.force_login(self.department_head_user)
        head_page = self.client.get(reverse("dashboard"))
        self.assertContains(head_page, reverse("combined_po_profile"))

        self.client.force_login(self.instructor_user)
        instructor_page = self.client.get(reverse("dashboard"))
        self.assertNotContains(
            instructor_page,
            reverse("combined_po_profile")
        )

        self.client.force_login(self.viewer_user)
        viewer_page = self.client.get(reverse("dashboard"))
        self.assertNotContains(viewer_page, reverse("combined_po_profile"))

    def test_unmeasured_outcome_is_distinct_from_zero_score(self):
        unmapped = ProgramOutcome.objects.create(
            code=12,
            description="Not mapped"
        )
        self.client.force_login(self.admin_user)

        response = self.client.get(
            reverse("combined_po_profile"),
            {"student": self.student.pk}
        )

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "0.0 / 100")
        self.assertContains(response, "Unmeasured")
        self.assertContains(response, unmapped.description)

        results = {
            item["outcome"].id: item["score"]
            for item in response.context["po_results"]
        }
        self.assertEqual(results[self.po.id], 0.0)
        self.assertIsNone(results[unmapped.id])

    def test_anonymous_user_is_redirected_to_login(self):
        response = self.client.get(reverse("combined_po_profile"))
        self.assertEqual(response.status_code, 302)
        self.assertIn(reverse("login"), response.url)
