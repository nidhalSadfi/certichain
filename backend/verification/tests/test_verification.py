import uuid
from unittest.mock import patch

from blockchain.client import get_client
from blockchain.exceptions import BlockchainUnavailable, TransactionRejected
from blockchain.keystore import load_account
from certificates.models import Certificate, StoredFile
from config.testing import CertiChainTestCase, upload
from verification.models import VerificationLog
from verification.services import masked_name


class VerificationTests(CertiChainTestCase):
    def setUp(self):
        super().setUp()
        self.university = self.make_university()
        self.student = self.make_student(self.university)
        self.certificate = self.issue(self.student)
        self.document = self.stored_document(self.certificate)
        self.client.logout()  # verifiers have no account
        self.url = f"/api/verification/{self.certificate['id']}/"

    def check(self, document=None, url=None):
        url = url or self.url
        if document is None:
            response = self.client.get(url)
        else:
            response = self.client.post(url, {"document": upload(document)}, format="multipart")
        self.assertEqual(response.status_code, 200, response.data)
        return response.data

    def test_valid_by_id_and_by_document(self):
        by_id = self.check()
        self.assertEqual((by_id["result"], by_id["document_source"]), ("VALID", "registry"))
        by_document = self.check(self.document)
        self.assertEqual((by_document["result"], by_document["document_source"]), ("VALID", "uploaded"))
        self.assertTrue(all(by_document["checks"].values()))
        self.assertEqual(by_document["blockchain"]["computed_hash"], self.certificate["sha256"])

    def test_one_changed_byte_is_detected(self):
        middle = len(self.document) // 2
        tampered = self.document[:middle] + bytes([self.document[middle] ^ 1]) + self.document[middle + 1 :]
        result = self.check(tampered)
        self.assertEqual((result["result"], result["reason"]), ("TAMPERED", "uploaded_differs"))
        self.assertFalse(result["checks"]["document_matches"])

    def test_altered_registry_copy_is_detected_and_the_original_still_verifies(self):
        StoredFile.objects.update(content=self.document + b"%edited")
        self.assertEqual(self.check()["reason"], "stored_differs")
        self.assertEqual(self.check(self.document)["result"], "VALID")

    def test_altered_database_hash_does_not_fool_verification(self):
        Certificate.objects.update(sha256="ab" * 32)
        self.assertEqual(self.check(self.document)["result"], "VALID")
        self.assertEqual(self.check(b"%PDF- forged")["result"], "TAMPERED")

    def test_revoked_even_with_the_genuine_document(self):
        self.client.force_login(self.university.admin)
        self.client.post(f"/api/certificates/{self.certificate['id']}/revoke/", {"reason": "Degree withdrawn"})
        self.client.logout()
        for document in (None, self.document):
            result = self.check(document)
            self.assertEqual(result["result"], "REVOKED")
            self.assertNotIn("Degree withdrawn", str(result))  # the reason is private

    def test_revocation_on_chain_counts_even_if_the_database_missed_it(self):
        certificate = Certificate.objects.get()
        client = get_client()
        client.wait(client.send_revocation(load_account(self.university.wallet_address), certificate.uuid))
        self.assertEqual(Certificate.objects.get().status, "ISSUED")
        self.assertEqual(self.check()["result"], "REVOKED")

    def test_unknown_id(self):
        result = self.check(url=f"/api/verification/{uuid.uuid4()}/")
        self.assertEqual((result["result"], result["certificate"]), ("NOT_FOUND", None))
        self.assertEqual(self.client.get("/api/verification/not-an-id/").status_code, 404)

    def test_record_never_registered_is_invalid_and_shows_nothing(self):
        with patch.object(type(get_client()), "send_registration", side_effect=TransactionRejected("no")):
            unfinished = self.issue(self.student, reference_number="ENG-2")
        self.client.logout()
        result = self.check(url=f"/api/verification/{unfinished['id']}/")
        self.assertEqual((result["result"], result["reason"]), ("INVALID", "not_registered"))
        self.assertIsNone(result["certificate"])

    def test_id_existing_on_chain_only_is_invalid(self):
        identifier = uuid.uuid4()
        client = get_client()
        client.wait(client.send_registration(load_account(self.university.wallet_address), identifier, uuid.uuid4().hex * 2))
        result = self.check(url=f"/api/verification/{identifier}/")
        self.assertEqual((result["result"], result["reason"]), ("INVALID", "no_record"))

    def test_entry_signed_by_another_wallet_is_invalid(self):
        other = self.make_university("sousse")
        Certificate.objects.update(university=other)
        result = self.check()
        self.assertEqual((result["result"], result["reason"]), ("INVALID", "wrong_issuer"))
        self.assertIsNone(result["certificate"])

    def test_missing_registry_copy_is_never_valid(self):
        certificate = Certificate.objects.get()
        certificate.document.storage.delete(certificate.document.name)
        self.assertEqual(self.check()["reason"], "document_missing")
        self.assertEqual(self.check(self.document)["result"], "VALID")

    def test_no_verdict_while_the_blockchain_is_down(self):
        with patch.object(type(get_client()), "get_certificate", side_effect=BlockchainUnavailable("down")):
            self.assertEqual(self.client.get(self.url).status_code, 503)

    def test_no_private_data_is_published(self):
        text = str(self.check(self.document))
        for private in ("Ben Salah", self.student.student_reference, self.student.user.email, "ENG-2026-001"):
            self.assertNotIn(private, text)
        self.assertEqual(masked_name("Amira Ben Salah"), "Amira B. S.")

    def test_logs_and_statistics(self):
        self.check()
        self.check(url=self.url + "?source=qr")
        self.check(self.document)
        self.check(b"%PDF- forged")
        self.assertEqual(
            sorted(VerificationLog.objects.values_list("source", "result")),
            [("LINK", "VALID"), ("QR", "VALID"), ("UPLOAD", "TAMPERED"), ("UPLOAD", "VALID")],
        )
        self.client.force_login(self.university.admin)
        data = self.client.get("/api/dashboard/university/").data
        self.assertEqual(data["verifications"]["total"], 4)
        self.assertEqual(data["verifications"]["by_result"]["TAMPERED"], 1)
        self.assertEqual(data["verifications"]["per_day"][-1]["count"], 4)
        self.assertEqual((data["certificates"]["ISSUED"], data["students"]), (1, 1))

    def test_upload_limits(self):
        self.assertEqual(self.client.post(self.url, {}, format="multipart").status_code, 400)
        self.assertEqual(self.client.post(self.url, {"document": upload(b"")}, format="multipart").status_code, 400)
