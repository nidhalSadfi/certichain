import re

from django.core import mail

from accounts.models import User
from config.testing import PASSWORD, CertiChainTestCase


class StudentTests(CertiChainTestCase):
    data = {"full_name": "Youssef Trabelsi", "student_reference": "2026-104", "email": "Youssef@student.test"}

    def setUp(self):
        super().setUp()
        self.university = self.make_university()
        self.client.force_login(self.university.admin)

    def test_registered_student_activates_the_account_from_the_link(self):
        response = self.client.post("/api/students/", self.data)
        self.assertEqual(response.status_code, 201, response.data)
        self.assertEqual(response.data["account_status"], "PENDING")
        self.assertEqual(mail.outbox[0].to, ["youssef@student.test"])
        uid, token = re.search(r"uid=([^&]+)&token=(\S+)", response.data["activation_link"]).groups()

        self.client.logout()
        login = {"login": "youssef@student.test", "password": PASSWORD}
        self.assertEqual(self.client.post("/api/auth/login/", login).status_code, 400)
        weak = self.client.post("/api/auth/set-password/", {"uid": uid, "token": token, "password": "1234567890"})
        self.assertEqual(weak.status_code, 400)
        done = self.client.post("/api/auth/set-password/", {"uid": uid, "token": token, "password": PASSWORD})
        self.assertEqual((done.status_code, done.data["role"], done.data["status"]), (200, "STUDENT", "ACTIVE"))
        self.assertEqual(self.client.post("/api/auth/login/", login).status_code, 200)

    def test_invite_is_refused_once_active(self):
        student = self.make_student(self.university)
        self.assertEqual(self.client.post(f"/api/students/{student.pk}/invite/").status_code, 409)
        student.user.status = User.Status.PENDING
        student.user.save()
        self.assertIn("activation_link", self.client.post(f"/api/students/{student.pk}/invite/").data)

    def test_duplicates_and_non_student_emails_are_rejected(self):
        self.client.post("/api/students/", self.data)
        cases = {
            "student_reference": {"email": "other@student.test"},
            "email": {"student_reference": "2026-105"},
        }
        for field, change in cases.items():
            response = self.client.post("/api/students/", {**self.data, **change})
            self.assertEqual((response.status_code, list(response.data)), (400, [field]))
        response = self.client.post(
            "/api/students/", {**self.data, "student_reference": "9", "email": self.university.official_email}
        )
        self.assertIn("email", response.data)

    def test_one_account_can_be_enrolled_at_two_universities(self):
        self.make_student(self.university)
        other = self.make_university("sousse")
        self.client.force_login(other.admin)
        response = self.client.post(
            "/api/students/", {"full_name": "Amira Ben Salah", "student_reference": "X1", "email": "amira@student.test"}
        )
        self.assertEqual(response.status_code, 201, response.data)
        self.assertNotIn("activation_link", response.data)
        self.assertEqual(User.objects.get(email="amira@student.test").enrolments.count(), 2)

    def test_activation_link_of_a_shared_account_is_only_emailed(self):
        """Otherwise a second university could open the account and read the first one's certificates."""
        self.client.post("/api/students/", self.data)
        self.client.force_login(self.make_university("sousse").admin)
        response = self.client.post("/api/students/", {**self.data, "student_reference": "X1"})
        self.assertEqual((response.status_code, response.data["account_status"]), (201, "PENDING"))
        self.assertIsNone(response.data["activation_link"])
        self.assertIsNone(self.client.post(f"/api/students/{response.data['id']}/invite/").data["activation_link"])
        self.assertEqual({message.to[0] for message in mail.outbox}, {"youssef@student.test"})
        self.assertEqual(len(mail.outbox), 3)

    def test_list_search_and_edit(self):
        student = self.make_student(self.university)
        self.make_student(self.university, "karim", "Karim Jaziri")
        found = self.client.get("/api/students/?search=amira").data["results"]
        self.assertEqual([s["full_name"] for s in found], ["Amira Ben Salah"])
        response = self.client.patch(
            f"/api/students/{student.pk}/", {"full_name": "Amira B. Salah", "email": "new@student.test"}
        )
        self.assertEqual((response.data["full_name"], response.data["email"]), ("Amira B. Salah", "amira@student.test"))

    def test_a_university_cannot_see_another_universitys_students(self):
        student = self.make_student(self.make_university("sousse"), "karim")
        self.assertEqual(self.client.get(f"/api/students/{student.pk}/").status_code, 404)
        self.assertEqual(self.client.get("/api/students/").data["count"], 0)

    def test_students_visitors_and_pending_universities_have_no_access(self):
        student = self.make_student(self.university)
        pending = self.make_university("sousse", approve=False)
        for user in (student.user, pending.admin, None):
            self.client.logout()
            if user:
                self.client.force_login(user)
            self.assertEqual(self.client.get("/api/students/").status_code, 403)
            self.assertEqual(self.client.post("/api/students/", self.data).status_code, 403)
