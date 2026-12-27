import re

from django.core import mail
from rest_framework.test import APIClient

from accounts.models import User
from config.testing import PASSWORD, CertiChainTestCase
from universities.models import University


class AuthenticationTests(CertiChainTestCase):
    def registration(self, **fields):
        return {
            "university_name": "University of Sfax",
            "registration_number": "TN-SFAX-01",
            "official_email": "Registrar@Sfax.test",
            "wallet_type": "MANAGED",
            "username": "sfax",
            "password": PASSWORD,
            **fields,
        }

    def test_registration_creates_a_pending_university(self):
        response = self.client.post("/api/auth/register/", self.registration())
        self.assertEqual(response.status_code, 201, response.data)
        self.assertEqual(response.data["university"]["status"], "PENDING")
        user = User.objects.get(username="sfax")
        self.assertEqual((user.role, user.email), ("UNIVERSITY", "registrar@sfax.test"))
        self.assertNotIn(PASSWORD, user.password)
        self.assertNotIn("password", response.data)

    def test_registration_cannot_choose_role_or_status(self):
        self.client.post(
            "/api/auth/register/", self.registration(role="PLATFORM", status="APPROVED", is_staff=True, is_superuser=True)
        )
        user = User.objects.get(username="sfax")
        self.assertEqual((user.role, user.is_staff, user.is_superuser), ("UNIVERSITY", False, False))
        self.assertEqual(user.university.status, "PENDING")

    def test_registration_rejects_bad_input(self):
        self.make_university(approve=False)
        cases = {
            "password": {"password": "short"},
            "official_email": {"official_email": "registrar@tunis.test"},
            "registration_number": {"registration_number": "reg-TUNIS"},
            "username": {"username": "TUNIS-admin"},
            "wallet_address": {"wallet_type": "EXTERNAL", "wallet_address": "0x123"},
        }
        for field, change in cases.items():
            with self.subTest(field):
                response = self.client.post("/api/auth/register/", self.registration(**change))
                self.assertEqual(response.status_code, 400)
                self.assertIn(field, response.data)
        self.assertEqual(University.objects.count(), 1)

    def test_login_with_username_or_email_then_logout(self):
        self.make_university(approve=False)
        for name in ("tunis-admin", "Registrar@Tunis.test"):
            response = self.client.post("/api/auth/login/", {"login": name, "password": PASSWORD})
            self.assertEqual(response.status_code, 200, response.data)
            self.assertEqual(self.client.get("/api/auth/session/").data["user"]["username"], "tunis-admin")
            self.assertEqual(self.client.post("/api/auth/logout/").status_code, 204)
            self.assertIsNone(self.client.get("/api/auth/session/").data["user"])
            self.assertEqual(self.client.get("/api/auth/me/").status_code, 403)

    def test_wrong_password_unknown_user_and_suspended_account_get_the_same_answer(self):
        user = self.make_university(approve=False).admin
        wrong = self.client.post("/api/auth/login/", {"login": user.username, "password": "nope"})
        unknown = self.client.post("/api/auth/login/", {"login": "ghost", "password": "nope"})
        user.status = User.Status.SUSPENDED
        user.save()
        suspended = self.client.post("/api/auth/login/", {"login": user.username, "password": PASSWORD})
        self.assertEqual([r.status_code for r in (wrong, unknown, suspended)], [400] * 3)
        self.assertEqual(wrong.data, unknown.data)
        self.assertEqual(wrong.data, suspended.data)

    def test_login_is_rate_limited(self):
        codes = [
            self.client.post("/api/auth/login/", {"login": "ghost", "password": "x"}).status_code for _ in range(11)
        ]
        self.assertEqual(codes[-1], 429)

    def test_csrf_token_is_required(self):
        user = self.make_university(approve=False).admin
        client = APIClient(enforce_csrf_checks=True)
        self.assertEqual(client.post("/api/auth/login/", {"login": "a", "password": "b"}).status_code, 403)
        client.force_login(user)
        self.assertEqual(client.patch("/api/auth/me/", {"first_name": "Eve"}).status_code, 403)

    def test_profile_update_cannot_change_role(self):
        self.client.force_login(self.make_university(approve=False).admin)
        response = self.client.patch("/api/auth/me/", {"first_name": "Leila", "role": "PLATFORM", "email": "x@y.test"})
        self.assertEqual(
            (response.data["first_name"], response.data["role"], response.data["email"]),
            ("Leila", "UNIVERSITY", "registrar@tunis.test"),
        )

    def test_change_password(self):
        user = self.make_university(approve=False).admin
        self.client.force_login(user)
        url = "/api/auth/change-password/"
        self.assertEqual(self.client.post(url, {"current_password": "x", "new_password": "Cedar-Wood-88"}).status_code, 400)
        self.assertEqual(
            self.client.post(url, {"current_password": PASSWORD, "new_password": "Cedar-Wood-88"}).status_code, 204
        )
        self.assertEqual(self.client.get("/api/auth/me/").status_code, 200)
        user.refresh_from_db()
        self.assertTrue(user.check_password("Cedar-Wood-88"))

    def test_reset_link_works_once_and_never_reveals_accounts(self):
        user = self.make_university(approve=False).admin
        known = self.client.post("/api/auth/request-link/", {"email": user.email})
        unknown = self.client.post("/api/auth/request-link/", {"email": "nobody@x.test"})
        self.assertEqual(known.data, unknown.data)
        self.assertEqual(len(mail.outbox), 1)
        uid, token = re.search(r"uid=([^&]+)&token=(\S+)", mail.outbox[0].body).groups()
        data = {"uid": uid, "token": token, "password": "Cedar-Wood-88"}
        self.assertEqual(self.client.post("/api/auth/set-password/", data).status_code, 200)
        self.assertEqual(self.client.post("/api/auth/set-password/", data).status_code, 400)

    def test_security_headers(self):
        response = self.client.get("/api/auth/me/")
        self.assertIn("default-src 'self'", response["Content-Security-Policy"])
        self.assertEqual(response["X-Frame-Options"], "DENY")
        self.assertEqual(response["X-Content-Type-Options"], "nosniff")
