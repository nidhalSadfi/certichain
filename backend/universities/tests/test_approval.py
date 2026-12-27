from django.db import IntegrityError, transaction
from eth_account import Account

from accounts.models import User
from blockchain.client import get_client
from blockchain.models import ServerWallet
from config.testing import CertiChainTestCase
from universities import services
from universities.models import University


class ApprovalTests(CertiChainTestCase):
    def test_approval_creates_an_encrypted_wallet_and_authorizes_it(self):
        university = self.make_university()
        self.assertTrue(get_client().is_authorized(university.wallet_address))
        self.assertGreater(get_client().balance(university.wallet_address), 0)
        self.assertIn("ciphertext", str(ServerWallet.objects.get(address=university.wallet_address).keystore))

    def test_external_wallet_is_authorized_without_a_server_key(self):
        address = Account.create().address
        self.make_university(wallet_type="EXTERNAL", wallet_address=address)
        self.assertTrue(get_client().is_authorized(address))
        self.assertFalse(ServerWallet.objects.exists())
        self.assertGreater(get_client().balance(address), 0)  # it can pay its own transaction fees

    def test_suspension_withdraws_the_right_to_issue(self):
        university = self.make_university()
        student = self.make_student(university)
        services.suspend(university)
        self.assertFalse(get_client().is_authorized(university.wallet_address))
        self.client.force_login(university.admin)
        self.assertEqual(self.client.post("/api/certificates/", self.issue_data(student)).status_code, 403)
        services.approve(university)
        self.assertTrue(get_client().is_authorized(university.wallet_address))

    def test_operator_approves_from_the_admin_site(self):
        operator = User.objects.create_superuser("operator", "operator@certichain.test", "x")
        university = self.make_university(approve=False)
        self.client.force_login(operator)
        response = self.client.post(
            "/admin/universities/university/", {"action": "approve", "_selected_action": [university.pk]}, format="multipart"
        )
        self.assertEqual(response.status_code, 302)
        university.refresh_from_db()
        self.assertEqual(university.status, "APPROVED")

    def test_database_refuses_an_approved_university_without_wallet(self):
        university = self.make_university(approve=False)
        with self.assertRaises(IntegrityError), transaction.atomic():
            University.objects.filter(pk=university.pk).update(status="APPROVED")

    def test_public_directory_only_lists_approved_universities(self):
        approved = self.make_university()
        self.make_university("sousse", approve=False)
        response = self.client.get("/api/universities/")
        self.assertEqual(
            [dict(item) for item in response.data["results"]],
            [{"name": approved.name, "wallet_address": approved.wallet_address}],
        )
