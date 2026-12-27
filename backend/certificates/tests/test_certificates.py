from unittest.mock import patch

import pymupdf
from django.conf import settings
from django.db import IntegrityError, transaction
from eth_account import Account
from eth_account.signers.local import LocalAccount

from blockchain.client import get_client
from blockchain.exceptions import BlockchainUnavailable, TransactionRejected
from certificates.models import Certificate
from certificates.pdf import sha256
from config.testing import CertiChainTestCase, make_pdf, upload


class IssuanceTests(CertiChainTestCase):
    def setUp(self):
        super().setUp()
        self.university = self.make_university()
        self.student = self.make_student(self.university)

    def test_generated_certificate_is_hashed_and_registered_on_chain(self):
        certificate = self.issue(self.student)
        self.assertEqual(certificate["status"], "ISSUED")
        document = self.stored_document(certificate)
        self.assertEqual(sha256(document), certificate["sha256"])

        entry = get_client().get_certificate(Certificate.objects.get().uuid)
        self.assertEqual(entry.document_hash, certificate["sha256"])
        self.assertEqual(entry.issuer, self.university.wallet_address)
        self.assertFalse(entry.revoked)
        receipt = get_client().wait(certificate["transaction_hash"])
        self.assertEqual(receipt["blockNumber"], certificate["block_number"])

        text = pymupdf.open(stream=document, filetype="pdf")[0].get_text()
        for expected in ("Amira Ben Salah", "Master of Engineering", certificate["id"]):
            self.assertIn(expected, text)

    def test_uploaded_pdf_is_kept_byte_for_byte(self):
        data = make_pdf("Official diploma")
        certificate = self.issue(self.student, document=upload(data))
        self.assertEqual(self.stored_document(certificate), data)
        self.assertEqual(certificate["sha256"], sha256(data))

    def test_arabic_names_can_be_printed(self):
        student = self.make_student(self.university, "arabic", "أميرة بن صالح")
        self.assertEqual(self.issue(student)["status"], "ISSUED")

    def test_invalid_input_is_refused_and_nothing_is_created(self):
        self.client.force_login(self.university.admin)
        foreign = self.make_student(self.make_university("sousse"), "karim")
        cases = {
            "document": {"document": upload(b"not a pdf")},
            "graduation_date": {"graduation_date": "2999-01-01"},
            "degree_title": {"degree_title": ""},
            "student": {"student": foreign.pk},
        }
        for field, change in cases.items():
            with self.subTest(field):
                response = self.client.post(
                    "/api/certificates/", self.issue_data(self.student, **change), format="multipart"
                )
                self.assertEqual((response.status_code, list(response.data)), (400, [field]))
        self.assertEqual(Certificate.objects.count(), 0)

    def test_duplicates_are_refused(self):
        document = make_pdf("Same file")
        self.issue(self.student, document=upload(document))
        same_reference = self.client.post("/api/certificates/", self.issue_data(self.student))
        self.assertIn("reference_number", same_reference.data)
        same_document = self.client.post(
            "/api/certificates/",
            self.issue_data(self.student, reference_number="ENG-2", document=upload(document)),
            format="multipart",
        )
        self.assertEqual(same_document.status_code, 409)
        self.assertEqual(Certificate.objects.count(), 1)

    def test_nothing_is_created_while_the_blockchain_is_down(self):
        self.client.force_login(self.university.admin)
        with patch.object(type(get_client()), "status", side_effect=BlockchainUnavailable("down")):
            response = self.client.post("/api/certificates/", self.issue_data(self.student))
        self.assertEqual((response.status_code, response.data["code"]), (503, "chain_unavailable"))
        self.assertEqual(Certificate.objects.count(), 0)

    def test_failed_registration_can_be_retried_or_discarded(self):
        client = type(get_client())
        with patch.object(client, "send_registration", side_effect=TransactionRejected("Refused for the test")):
            first = self.issue(self.student)
            second = self.issue(self.student, reference_number="ENG-2")
        self.assertEqual((first["status"], first["failure_reason"]), ("FAILED", "Refused for the test"))
        self.assertEqual(self.client.get(f"/api/certificates/{first['id']}/qr/").status_code, 409)

        retried = self.client.post(f"/api/certificates/{first['id']}/register/")
        self.assertEqual(retried.data["certificate"]["status"], "ISSUED")
        self.assertEqual(self.client.delete(f"/api/certificates/{second['id']}/").status_code, 204)
        self.assertEqual(self.client.delete(f"/api/certificates/{first['id']}/").status_code, 409)

    def test_registration_interrupted_after_sending_is_recovered_without_a_second_transaction(self):
        client = type(get_client())
        with patch.object(client, "wait_for_event", side_effect=BlockchainUnavailable("lost")):
            certificate = self.issue(self.student)
        self.assertEqual(certificate["status"], "PENDING")
        with patch.object(client, "send_registration", side_effect=AssertionError("sent twice")):
            response = self.client.post(f"/api/certificates/{certificate['id']}/register/")
        self.assertEqual(response.data["certificate"]["status"], "ISSUED")
        self.assertEqual(response.data["certificate"]["transaction_hash"], certificate["transaction_hash"])

    def test_database_refuses_an_issued_certificate_without_transaction(self):
        self.issue(self.student)
        with self.assertRaises(IntegrityError), transaction.atomic():
            Certificate.objects.update(transaction_hash="")


class RevocationTests(CertiChainTestCase):
    def setUp(self):
        super().setUp()
        self.university = self.make_university()
        self.student = self.make_student(self.university)
        self.certificate = self.issue(self.student)
        self.url = f"/api/certificates/{self.certificate['id']}/revoke/"

    def test_issuer_revokes_with_a_reason(self):
        self.assertEqual(self.client.post(self.url, {}).status_code, 400)
        response = self.client.post(self.url, {"reason": "Issued by mistake"})
        self.assertEqual(response.status_code, 200, response.data)
        self.assertEqual(response.data["certificate"]["status"], "REVOKED")
        self.assertEqual(response.data["certificate"]["revocation"]["reason"], "Issued by mistake")
        self.assertTrue(get_client().get_certificate(Certificate.objects.get().uuid).revoked)
        self.assertEqual(self.client.post(self.url, {"reason": "Again please"}).status_code, 409)

    def test_nobody_else_can_revoke(self):
        other = self.make_university("sousse")
        for user, expected in ((other.admin, 404), (self.student.user, 403)):
            self.client.force_login(user)
            self.assertEqual(self.client.post(self.url, {"reason": "Not allowed"}).status_code, expected)
        self.client.logout()
        self.assertEqual(self.client.post(self.url, {"reason": "Not allowed"}).status_code, 403)
        self.assertFalse(get_client().get_certificate(Certificate.objects.get().uuid).revoked)

    def test_the_contract_itself_refuses_another_universitys_wallet(self):
        from blockchain.keystore import load_account

        other = self.make_university("sousse")
        with self.assertRaisesMessage(TransactionRejected, "Only the university that issued"):
            get_client().send_revocation(load_account(other.wallet_address), Certificate.objects.get().uuid)

    def test_the_contract_itself_refuses_an_unauthorized_wallet(self):
        outsider = Account.create()
        get_client().fund(outsider.address)
        with self.assertRaisesMessage(TransactionRejected, "not authorized"):
            get_client().send_registration(outsider, self.student.user and Certificate().uuid, "ab" * 32)


class AccessTests(CertiChainTestCase):
    def setUp(self):
        super().setUp()
        self.university = self.make_university()
        self.student = self.make_student(self.university)
        self.certificate = self.issue(self.student)
        self.url = f"/api/certificates/{self.certificate['id']}/"

    def test_student_reads_own_certificate_but_cannot_change_anything(self):
        self.client.force_login(self.student.user)
        self.assertEqual(self.client.get("/api/certificates/").data["count"], 1)
        for path in ("", "document/", "qr/", "chain/"):
            self.assertEqual(self.client.get(self.url + path).status_code, 200, path)
        self.assertEqual(self.client.post("/api/certificates/", self.issue_data(self.student)).status_code, 403)
        self.assertEqual(self.client.post(self.url + "register/").status_code, 403)
        self.assertEqual(self.client.delete(self.url).status_code, 403)
        self.assertEqual(self.client.patch(self.url, {"degree_title": "PhD"}).status_code, 405)

    def test_others_cannot_read_the_certificate_or_its_document(self):
        stranger = self.make_student(self.university, "karim")
        other = self.make_university("sousse")
        for user in (stranger.user, other.admin):
            self.client.force_login(user)
            self.assertEqual(self.client.get("/api/certificates/").data["count"], 0)
            for path in ("", "document/", "qr/", "chain/"):
                self.assertEqual(self.client.get(self.url + path).status_code, 404)
        self.client.logout()
        self.assertEqual(self.client.get(self.url + "document/").status_code, 403)

    def test_stored_files_have_no_public_address(self):
        name = Certificate.objects.get().document.name
        for path in (f"/{name}", f"/media/{name}", f"/assets/{name}", f"/storage/{name}"):
            self.assertEqual(self.client.get(path).status_code, 404)

    def test_search_and_filters(self):
        self.issue(self.student, reference_number="ENG-2", degree_title="Bachelor of Arts", graduation_date="2020-06-30")
        for query, expected in {
            "search=bachelor": 1,
            "search=ENG-2026-001": 1,
            "search=nothing": 0,
            "search=' OR 1=1 --": 0,
            "status=ISSUED": 2,
            "status=REVOKED": 0,
            "graduated_to=2021-01-01": 1,
            "graduated_from=2021-01-01": 1,
        }.items():
            self.assertEqual(self.client.get(f"/api/certificates/?{query}").data["count"], expected, query)
        for query in ("status=WRONG", "graduated_to=2021-99-99", "student=x"):
            self.assertEqual(self.client.get(f"/api/certificates/?{query}").status_code, 400, query)


class BrowserWalletTests(CertiChainTestCase):
    """The university signs with its own wallet. `sign` plays the part of MetaMask."""

    def setUp(self):
        super().setUp()
        self.wallet: LocalAccount = Account.create()
        get_client().fund(self.wallet.address)
        self.university = self.make_university(wallet_type="EXTERNAL", wallet_address=self.wallet.address)
        self.student = self.make_student(self.university)

    def sign(self, transaction, wallet=None):
        wallet = wallet or self.wallet
        w3 = get_client().w3
        signed = wallet.sign_transaction(
            {
                "to": transaction["to"],
                "data": transaction["data"],
                "gas": int(transaction["gas"], 16),
                "chainId": int(transaction["chainId"], 16),
                "gasPrice": w3.eth.gas_price,
                "nonce": w3.eth.get_transaction_count(wallet.address),
            }
        )
        return "0x" + bytes(w3.eth.send_raw_transaction(signed.raw_transaction)).hex()

    def prepare(self, **fields):
        self.client.force_login(self.university.admin)
        response = self.client.post("/api/certificates/", self.issue_data(self.student, **fields))
        self.assertEqual(response.status_code, 201, response.data)
        return response.data["certificate"], response.data["transaction"]

    def test_issue_and_revoke_with_the_universitys_own_wallet(self):
        certificate, unsigned = self.prepare()
        self.assertEqual((certificate["status"], unsigned["from"]), ("PENDING", self.wallet.address))
        url = f"/api/certificates/{certificate['id']}/"
        issued = self.client.post(url + "register/", {"transaction_hash": self.sign(unsigned)})
        self.assertEqual(issued.data["certificate"]["status"], "ISSUED", issued.data)

        reason = {"reason": "Issued by mistake"}
        unsigned = self.client.post(url + "revoke/", reason).data["transaction"]
        revoked = self.client.post(url + "revoke/", {**reason, "transaction_hash": self.sign(unsigned)})
        self.assertEqual(revoked.data["certificate"]["status"], "REVOKED")

    def test_signature_not_reported_back_is_found_on_the_chain(self):
        certificate, unsigned = self.prepare()
        digest = self.sign(unsigned)  # the browser closes before telling the server
        response = self.client.post(f"/api/certificates/{certificate['id']}/register/")
        self.assertEqual(response.data["certificate"]["transaction_hash"], digest)
        self.assertEqual(response.data["certificate"]["status"], "ISSUED")

    def test_transaction_of_another_certificate_is_refused(self):
        first, first_unsigned = self.prepare()
        second, _ = self.prepare(reference_number="ENG-2")
        digest = self.sign(first_unsigned)
        response = self.client.post(f"/api/certificates/{second['id']}/register/", {"transaction_hash": digest})
        self.assertEqual((response.status_code, response.data["code"]), (409, "transaction_rejected"))
        self.assertEqual(Certificate.objects.get(uuid=second["id"]).status, "FAILED")


class SecretsTests(CertiChainTestCase):
    def test_no_key_is_exposed_by_the_api(self):
        certificate = self.issue(self.make_student(self.make_university()))
        body = self.client.get(f"/api/certificates/{certificate['id']}/").content.decode()
        body += self.client.get("/api/universities/me/").content.decode() + self.client.get("/api/auth/me/").content.decode()
        for secret in (settings.REGISTRY_OWNER_PRIVATE_KEY[2:], settings.KEYSTORE_PASSPHRASE, "ciphertext"):
            self.assertNotIn(secret, body)
