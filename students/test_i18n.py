from django.conf import settings
from django.contrib.auth.models import Group, User
from django.core.files.uploadedfile import SimpleUploadedFile
from django.db import connection
from django.test import TestCase
from django.urls import reverse
from django.utils import translation

from .csv_import import import_grades_from_csv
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


class LanguageTestMixin:

    def set_language(self, language, next_url="/"):
        return self.client.post(
            reverse("set_language"),
            {"language": language, "next": next_url},
        )

    def grant_roles(self, user, *role_names):
        for name in role_names:
            group = Group.objects.get(name=name)
            user.groups.add(group)


class LanguageSelectionTests(LanguageTestMixin, TestCase):

    def setUp(self):
        self.user = User.objects.create_user(
            username="i18n_user",
            password="TestPassword123!"
        )
        self.grant_roles(self.user, "Admin")

    def test_english_is_default(self):
        response = self.client.get(reverse("login"))

        self.assertContains(response, '<html lang="en">')
        self.assertContains(response, "Welcome back")

    def test_browser_language_does_not_override_default(self):
        response = self.client.get(
            reverse("login"),
            HTTP_ACCEPT_LANGUAGE="tr-TR,tr;q=0.9"
        )

        self.assertContains(response, '<html lang="en">')
        self.assertContains(response, "Welcome back")

    def test_switcher_is_available_on_login_page(self):
        response = self.client.get(reverse("login"))

        self.assertContains(response, 'class="lang-switch login-lang-switch"')
        self.assertContains(response, f'action="{reverse("set_language")}"')
        self.assertRegex(
            response.content.decode(),
            r'name="language"\s+value="en"[\s\S]*name="language"\s+value="tr"'
        )
        self.assertContains(response, 'aria-label="Türkçe"')

    def test_anonymous_user_can_switch_language(self):
        response = self.set_language("tr", reverse("login"))

        self.assertRedirects(response, reverse("login"), fetch_redirect_response=False)
        self.assertEqual(
            response.cookies[settings.LANGUAGE_COOKIE_NAME].value, "tr"
        )

        page = self.client.get(reverse("login"))
        self.assertContains(page, '<html lang="tr">')
        self.assertContains(page, "Tekrar hoş geldiniz")
        self.assertContains(page, "Giriş Yap")

    def test_switching_back_to_english(self):
        self.set_language("tr")
        self.set_language("en")

        page = self.client.get(reverse("login"))
        self.assertContains(page, '<html lang="en">')
        self.assertContains(page, "Welcome back")

    def test_unsupported_language_falls_back_to_english(self):
        self.client.cookies[settings.LANGUAGE_COOKIE_NAME] = "de"

        page = self.client.get(reverse("login"))

        self.assertContains(page, '<html lang="en">')

    def test_language_persists_through_login(self):
        self.set_language("tr", reverse("login"))

        response = self.client.post(reverse("login"), {
            "username": "i18n_user",
            "password": "TestPassword123!",
            "login_role": "admin",
        })
        self.assertRedirects(response, reverse("dashboard"), fetch_redirect_response=False)

        dashboard = self.client.get(reverse("dashboard"))
        self.assertContains(dashboard, '<html lang="tr">')
        self.assertContains(dashboard, "Akademik Genel Bakış")

    def test_language_persists_through_logout(self):
        self.client.force_login(self.user)
        self.set_language("tr")

        response = self.client.post(reverse("logout"))
        self.assertRedirects(response, reverse("login"), fetch_redirect_response=False)

        login_page = self.client.get(reverse("login"))
        self.assertContains(login_page, '<html lang="tr">')
        self.assertContains(login_page, "Tekrar hoş geldiniz")

    def test_language_persists_across_navigation(self):
        self.client.force_login(self.user)
        self.set_language("tr", reverse("student_list"))

        for url_name, text in [
            ("student_list", "Öğrenci Yönetimi"),
            ("course_list", "Ders Yönetimi"),
            ("grade_list", "Not Yönetimi"),
        ]:
            page = self.client.get(reverse(url_name))
            self.assertContains(page, text)

    def test_invalid_login_message_is_translated(self):
        self.set_language("tr", reverse("login"))

        response = self.client.post(reverse("login"), {
            "username": "i18n_user",
            "password": "wrong",
        })

        self.assertContains(
            response,
            "Kullanıcı adı veya şifre hatalı. Lütfen tekrar deneyin."
        )


class TranslatedPagesTests(LanguageTestMixin, TestCase):

    def setUp(self):
        self.user = User.objects.create_user(
            username="i18n_pages",
            password="TestPassword123!"
        )
        self.grant_roles(self.user, "Admin", "Department Head")
        self.client.force_login(self.user)

        self.student = Student.objects.create(
            student_number="2001",
            first_name="Ayşe",
            last_name="Kaya",
            email="ayse@example.com"
        )
        self.course = Course.objects.create(
            course_code="CSE311",
            course_name="Software Engineering",
            semester="Fall"
        )
        self.enrollment = Enrollment.objects.create(
            student=self.student, course=self.course
        )
        self.lo = LearningOutcome.objects.create(
            course=self.course,
            code="LO1",
            description="Design software systems"
        )
        self.po = ProgramOutcome.objects.create(
            code=1,
            description="Engineering knowledge"
        )
        self.lo_po = LearningOutcomeProgramOutcome.objects.create(
            learning_outcome=self.lo, program_outcome=self.po, weight=3
        )
        self.assessment = Assessment.objects.create(
            course=self.course, name="Midterm", weight=40
        )
        AssessmentLearningOutcome.objects.create(
            assessment=self.assessment, learning_outcome=self.lo, weight=1
        )
        self.grade = Grade.objects.create(
            enrollment=self.enrollment, assessment=self.assessment, score=72.5
        )
        self.refresh_course_po_report()

    def refresh_course_po_report(self):
        # TestCase wraps each test in a transaction, so the on_commit
        # materialized-view refresh never runs. Refresh explicitly so the
        # PostgreSQL report path has rows and the translated chart heading
        # is rendered.
        if connection.vendor != "postgresql":
            return
        with connection.cursor() as cursor:
            cursor.execute("REFRESH MATERIALIZED VIEW course_po_report_mv")

    def page_urls(self):
        return [
            reverse("dashboard"),
            reverse("student_list"),
            reverse("student_create"),
            reverse("student_edit", args=[self.student.pk]),
            reverse("student_delete", args=[self.student.pk]),
            reverse("course_list"),
            reverse("course_create"),
            reverse("course_edit", args=[self.course.pk]),
            reverse("course_delete", args=[self.course.pk]),
            reverse("enrollment_list"),
            reverse("enrollment_create"),
            reverse("enrollment_edit", args=[self.enrollment.pk]),
            reverse("enrollment_delete", args=[self.enrollment.pk]),
            reverse("program_outcome_list"),
            reverse("program_outcome_create"),
            reverse("program_outcome_edit", args=[self.po.pk]),
            reverse("program_outcome_delete", args=[self.po.pk]),
            reverse("learning_outcome_list"),
            reverse("learning_outcome_create"),
            reverse("learning_outcome_edit", args=[self.lo.pk]),
            reverse("learning_outcome_delete", args=[self.lo.pk]),
            reverse("lo_po_list"),
            reverse("lo_po_create"),
            reverse("lo_po_edit", args=[self.lo_po.pk]),
            reverse("lo_po_delete", args=[self.lo_po.pk]),
            reverse("assessment_list"),
            reverse("assessment_create"),
            reverse("assessment_edit", args=[self.assessment.pk]),
            reverse("assessment_delete", args=[self.assessment.pk]),
            reverse("assessment_lo_list"),
            reverse("assessment_lo_create"),
            reverse("grade_list"),
            reverse("grade_create"),
            reverse("grade_edit", args=[self.grade.pk]),
            reverse("grade_delete", args=[self.grade.pk]),
            reverse("grade_csv_upload"),
            reverse("performance_results"),
            reverse("course_po_report") + f"?course={self.course.pk}",
            reverse("combined_po_profile") + f"?student={self.student.pk}",
            reverse("department_performance_dashboard"),
            reverse("my_grades_class_average") + f"?course={self.course.pk}&student={self.student.pk}",
        ]

    def test_every_page_renders_in_both_languages(self):
        for language, nav_text in [("en", "Dashboard"), ("tr", "Gösterge Paneli")]:
            self.set_language(language)

            for url in self.page_urls():
                with self.subTest(language=language, url=url):
                    response = self.client.get(url)
                    self.assertEqual(response.status_code, 200)
                    self.assertContains(response, f'<html lang="{language}">')
                    self.assertContains(response, nav_text)

    def test_delete_confirmation_is_translated(self):
        self.set_language("tr")

        response = self.client.get(
            reverse("student_delete", args=[self.student.pk])
        )

        self.assertContains(response, "Emin misiniz?")
        self.assertContains(response, "Bu işlem geri alınamaz.")
        self.assertContains(response, "Evet, Öğrenciyi Sil")

    def test_user_entered_records_are_not_translated(self):
        self.set_language("tr")

        response = self.client.get(reverse("course_list"))

        self.assertContains(response, "Software Engineering")
        self.assertContains(response, "Fall")

    def test_form_labels_are_translated(self):
        self.set_language("tr")

        response = self.client.get(reverse("student_create"))

        self.assertContains(response, "Öğrenci numarası")
        self.assertContains(response, "E-posta")

    def test_search_counter_template_is_translated(self):
        self.set_language("tr")

        response = self.client.get(reverse("student_list"))

        self.assertContains(
            response, "__TOTAL__ öğrenciden __VISIBLE__ tanesi gösteriliyor"
        )

    def test_report_scores_are_localized_but_chart_widths_are_not(self):
        url = reverse("performance_results") + f"?enrollment={self.enrollment.pk}"

        self.set_language("tr")
        response = self.client.get(url)
        self.assertContains(response, "72,5 / 100")
        self.assertContains(response, 'data-bar-width="72.5"')
        self.assertContains(response, "Öğrenme Çıktısı Sonuçları")

        self.set_language("en")
        response = self.client.get(url)
        self.assertContains(response, "72.5 / 100")
        self.assertContains(response, 'data-bar-width="72.5"')

    def test_course_po_report_is_translated(self):
        self.set_language("tr")

        response = self.client.get(
            reverse("course_po_report") + f"?course={self.course.pk}"
        )

        self.assertContains(response, "Program Çıktısı Başarısı")
        self.assertContains(response, "Puan özeti")

    def test_combined_po_profile_is_translated(self):
        self.set_language("tr")

        response = self.client.get(
            reverse("combined_po_profile") + f"?student={self.student.pk}"
        )

        self.assertContains(response, "Birleşik Öğrenci Program Çıktısı Profili")
        self.assertContains(response, "Birleşik PÇ Profili")
        self.assertContains(response, "72,5 / 100")
        self.assertContains(response, 'data-bar-width="72.5"')

    def test_department_performance_dashboard_is_translated(self):
        self.set_language("tr")

        response = self.client.get(
            reverse("department_performance_dashboard")
        )

        self.assertContains(response, "Bölüm Performans Paneli")
        self.assertContains(response, "Bölüm Performansı")
        self.assertContains(response, "Toplama yöntemi")
        self.assertContains(response, "72,5")
        self.assertContains(response, 'data-bar-width="72.5"')

    def test_student_dashboard_chart_is_translated(self):
        student_user = User.objects.create_user(
            username="i18n_student_dashboard",
            password="TestPassword123!"
        )
        self.grant_roles(student_user, "Student")
        self.student.user = student_user
        self.student.save(update_fields=["user"])

        self.client.force_login(student_user)
        self.set_language("tr")

        response = self.client.get(reverse("dashboard"))

        self.assertContains(response, "Program Çıktısı Performansım")
        self.assertContains(response, "Kayıtlı derslerdeki birleşik puanlar")
        self.assertContains(response, "Birleşik PÇ Profilini Görüntüle")
        self.assertContains(response, "Akademik Performans")
        self.assertContains(
            response,
            "Birleşik Program Çıktısı puanlarınız bu panelde gösterilir."
        )
        self.assertContains(
            response,
            "Ayrıntılı ÖÇ ve PÇ sonuçları için raporları açın."
        )
        self.assertContains(response, "72,5")
        self.assertContains(response, 'data-bar-width="72.5"')
        self.assertNotContains(response, "Recorded activity")
        self.assertNotContains(response, "Kayıtlı veriler")
        self.assertNotContains(response, "Sistem hacmi")
        self.assertNotContains(
            response,
            "Bu panel yalnızca kayıt sayılarını gösterir."
        )

    def test_my_grades_class_average_page_is_translated(self):
        student_user = User.objects.create_user(
            username="i18n_my_grades_class_average",
            password="TestPassword123!"
        )
        self.grant_roles(student_user, "Student")
        self.student.user = student_user
        self.student.save(update_fields=["user"])

        self.client.force_login(student_user)
        self.set_language("tr")

        response = self.client.get(
            reverse("my_grades_class_average") + f"?course={self.course.pk}"
        )

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Notlarım ve Sınıf Ortalaması")
        self.assertContains(response, "Ders Seçin")
        self.assertContains(response, "Sınıf ortalaması")
        self.assertContains(response, "Ağırlık")
        self.assertContains(
            response,
            "Her değerlendirme satırı puanınızı, kaydedilmiş puanların sınıf ortalamasını"
        )
        self.assertContains(response, "72,5")
        self.assertContains(response, 'data-score-height="72.5"')
        self.assertNotContains(response, "Öğrenci ve Sınıf Ortalaması")

    def test_staff_class_average_page_is_translated(self):
        self.set_language("tr")

        response = self.client.get(
            reverse("my_grades_class_average")
            + f"?course={self.course.pk}&student={self.student.pk}"
        )

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Öğrenci ve Sınıf Ortalaması")
        self.assertContains(response, "Ders ve Öğrenci Seçin")
        self.assertContains(response, "Öğrenci puanı")
        self.assertContains(response, "Sınıf ortalaması")
        self.assertContains(response, "72,5")
        self.assertContains(response, 'data-score-height="72.5"')
        self.assertNotContains(response, "Notlarım ve Sınıf Ortalaması")

    def test_grouped_course_grades_page_is_translated(self):
        self.set_language("tr")

        response = self.client.get(reverse("grade_list"))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Not Yönetimi")
        self.assertContains(response, "Öğrenci notlarını derslere göre gruplanmış olarak inceleyin.")
        self.assertContains(response, "Dersleri ve öğrencileri filtreleyin")
        self.assertContains(response, "Ağırlıklı ders ortalaması")
        self.assertContains(response, "Sınıf ortalaması")

    def test_instructor_dashboard_view_labels_are_translated(self):
        instructor = User.objects.create_user(
            username="i18n_instructor_dashboard",
            password="TestPassword123!"
        )
        self.grant_roles(instructor, "Instructor")
        self.course.instructors.add(instructor)
        self.client.force_login(instructor)
        self.set_language("tr")

        response = self.client.get(reverse("dashboard"))

        self.assertContains(response, "Öğrencileri Görüntüle")
        self.assertContains(response, "Dersleri Görüntüle")
        self.assertContains(response, "Ders Kayıtlarını Görüntüle")
        self.assertContains(response, "PÇ'leri Görüntüle")
        self.assertContains(response, "ÖÇ'leri Yönet")
        self.assertContains(response, "ÖÇ-PÇ Eşleştirmesi")
        self.assertContains(response, "Eşleştirmeleri Görüntüle")
        self.assertContains(response, "Değerlendirmeleri Görüntüle")
        self.assertContains(response, "Değerlendirme-ÖÇ Eşleştirmesi")
        self.assertContains(response, "Eşleştirmeleri Yönet")
        self.assertNotContains(response, "View Students")
        self.assertNotContains(response, "View Courses")
        self.assertNotContains(response, "LO-PO Mapping")
        self.assertNotContains(response, "Assessment-LO Mapping")

    def test_student_dashboard_view_labels_are_translated(self):
        student_user = User.objects.create_user(
            username="i18n_student_view_labels",
            password="TestPassword123!"
        )
        self.grant_roles(student_user, "Student")
        self.student.user = student_user
        self.student.save(update_fields=["user"])
        self.client.force_login(student_user)
        self.set_language("tr")

        response = self.client.get(reverse("dashboard"))

        self.assertContains(response, "ÖÇ'leri Görüntüle")
        self.assertContains(response, "Notları Görüntüle")
        self.assertContains(response, "Eşleştirmeleri Görüntüle")
        self.assertNotContains(response, "View LOs")
        self.assertNotContains(response, "View Grades")
        self.assertNotContains(response, "View Mappings")

    def test_assessment_and_mapping_pages_are_translated(self):
        self.set_language("tr")

        assessments = self.client.get(reverse("assessment_list"))
        self.assertContains(assessments, "Ders Değerlendirme Ağırlığı Özeti")
        self.assertContains(assessments, "Toplam Ağırlık")
        self.assertContains(assessments, "Ağırlık (%)")
        self.assertNotContains(assessments, "Course Assessment Weight Summary")

        lo_po = self.client.get(reverse("lo_po_list"))
        self.assertContains(lo_po, "ÖÇ-PÇ Eşleştirmesi")
        self.assertContains(lo_po, "Öğrenme Çıktısı - Program Çıktısı Eşleştirmesi")
        self.assertNotContains(lo_po, "LO-PO Mapping")

        assessment_lo = self.client.get(reverse("assessment_lo_list"))
        self.assertContains(assessment_lo, "Değerlendirme-ÖÇ Eşleştirmesi")
        self.assertNotContains(assessment_lo, "Assessment-LO Mapping")

    def test_assessment_lo_delete_page_is_translated(self):
        mapping = AssessmentLearningOutcome.objects.get(
            assessment=self.assessment,
            learning_outcome=self.lo
        )
        self.set_language("tr")

        response = self.client.get(
            reverse("assessment_lo_delete", args=[mapping.pk])
        )

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Bu ilişkiyi silmek istediğinizden emin misiniz?")
        self.assertContains(response, "Evet, Eşleştirmeyi Sil")
        self.assertNotContains(response, "Are you sure you want to delete this relationship?")


class TranslatedValidationTests(LanguageTestMixin, TestCase):

    def setUp(self):
        self.user = User.objects.create_user(
            username="i18n_forms",
            password="TestPassword123!"
        )
        self.grant_roles(self.user, "Admin")
        self.client.force_login(self.user)

        self.course = Course.objects.create(
            course_code="CSE101", course_name="Programming", semester="Fall"
        )
        self.other_course = Course.objects.create(
            course_code="CSE102", course_name="Data Structures", semester="Spring"
        )
        self.student = Student.objects.create(
            student_number="3001",
            first_name="Mehmet",
            last_name="Öztürk",
            email="mehmet@example.com"
        )
        self.enrollment = Enrollment.objects.create(
            student=self.student, course=self.course
        )
        self.other_assessment = Assessment.objects.create(
            course=self.other_course, name="Final", weight=60
        )
        self.assessment = Assessment.objects.create(
            course=self.course, name="Midterm", weight=40
        )

    def test_required_field_message_is_translated(self):
        self.set_language("tr")

        response = self.client.post(reverse("student_create"), {})

        self.assertContains(response, "Bu alan zorunludur.")

    def test_unique_message_uses_translated_field_names(self):
        self.set_language("tr")

        response = self.client.post(reverse("student_create"), {
            "student_number": "3001",
            "first_name": "Zeynep",
            "last_name": "Demir",
            "email": "zeynep@example.com",
        })

        self.assertContains(response, "Öğrenci numarası")
        self.assertContains(response, "zaten mevcut")

    def test_custom_form_validation_is_translated(self):
        self.set_language("tr")

        response = self.client.post(reverse("grade_create"), {
            "enrollment": self.enrollment.pk,
            "assessment": self.other_assessment.pk,
            "score": 80,
        })

        self.assertContains(
            response,
            "Değerlendirme ve öğrencinin ders kaydı aynı derse ait olmalıdır."
        )
        self.assertEqual(Grade.objects.count(), 0)

    def test_custom_form_validation_stays_english_by_default(self):
        response = self.client.post(reverse("grade_create"), {
            "enrollment": self.enrollment.pk,
            "assessment": self.other_assessment.pk,
            "score": 80,
        })

        self.assertContains(
            response,
            "The assessment and student enrollment must belong to the same course."
        )

    def test_csv_import_errors_are_translated(self):
        csv_file = SimpleUploadedFile(
            "grades.csv",
            b"student_number,score\n3001,150\n9999,50\n",
            content_type="text/csv"
        )

        with translation.override("tr"):
            saved_count, errors = import_grades_from_csv(csv_file, self.assessment)

        self.assertEqual(saved_count, 0)
        self.assertEqual(
            errors,
            [
                "Satır 2: puan 0 ile 100 arasında olmalıdır.",
                "Satır 3: 9999 numaralı öğrenci CSE101 dersine kayıtlı değil.",
            ]
        )
        self.assertEqual(Grade.objects.count(), 0)

    def test_csv_upload_page_and_success_message_are_translated(self):
        self.set_language("tr")

        page = self.client.get(reverse("grade_csv_upload"))
        self.assertContains(page, "CSV'den Not Yükle")
        self.assertContains(page, "<strong>student_number</strong>")

        response = self.client.post(reverse("grade_csv_upload"), {
            "assessment": self.assessment.pk,
            "csv_file": SimpleUploadedFile(
                "grades.csv",
                b"student_number,score\n3001,88\n",
                content_type="text/csv"
            ),
        }, follow=True)

        self.assertRedirects(response, reverse("grade_list"))
        self.assertContains(response, "1 not kaydedildi.")
        self.assertEqual(Grade.objects.get().score, 88)

    def test_csv_wrong_extension_message_is_translated(self):
        self.set_language("tr")

        response = self.client.post(reverse("grade_csv_upload"), {
            "assessment": self.assessment.pk,
            "csv_file": SimpleUploadedFile(
                "grades.txt", b"student_number,score\n", content_type="text/plain"
            ),
        })

        self.assertContains(response, "Lütfen .csv uzantılı bir dosya yükleyin.")

    def test_success_message_is_translated(self):
        self.set_language("tr")

        response = self.client.post(reverse("student_create"), {
            "student_number": "2099",
            "first_name": "Deniz",
            "last_name": "Kaya",
            "email": "deniz.kaya@example.com",
        }, follow=True)

        self.assertContains(response, "Öğrenci başarıyla oluşturuldu.")
        self.assertNotContains(response, "Student created successfully.")

    def test_csv_import_error_banner_is_translated(self):
        self.set_language("tr")

        response = self.client.post(reverse("grade_csv_upload"), {
            "assessment": self.assessment.pk,
            "csv_file": SimpleUploadedFile(
                "grades.csv",
                b"student_number,score\n3001,150\n",
                content_type="text/csv"
            ),
        })

        self.assertContains(
            response,
            "Bazı notlar içe aktarılamadı. Aşağıdaki hataları inceleyin."
        )
