import hashlib

import pymupdf
from django.core.exceptions import ValidationError
from django.test import SimpleTestCase, override_settings

from certificates import pdf
from config.testing import make_pdf, upload


class PdfTests(SimpleTestCase):
    def test_sha256_matches_the_standard(self):
        self.assertEqual(pdf.sha256(b"abc"), "ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad")
        data = make_pdf()
        self.assertEqual(pdf.sha256(data), hashlib.sha256(data).hexdigest())
        self.assertNotEqual(pdf.sha256(data), pdf.sha256(data + b" "))

    def test_accepts_a_normal_pdf(self):
        pdf.validate_pdf(make_pdf())

    def assert_refused(self, data, message):
        with self.assertRaisesMessage(ValidationError, message):
            pdf.validate_pdf(data)

    def test_refuses_other_files_and_damaged_pdfs(self):
        self.assert_refused(b"MZ\x90\x00 program", "not a PDF")
        self.assert_refused(b"<html>%PDF-1.7</html>", "not a PDF")
        self.assert_refused(b"%PDF-1.7\nnothing useful", "damaged")

    def test_refuses_encrypted_scripted_and_long_pdfs(self):
        encrypted = make_pdf(encryption=pymupdf.PDF_ENCRYPT_AES_256, user_pw="secret", owner_pw="secret")
        self.assert_refused(encrypted, "Password-protected")

        document = pymupdf.open(stream=make_pdf(), filetype="pdf")
        document.xref_set_key(document.pdf_catalog(), "OpenAction", "<</S/JavaScript/JS(app.alert\\(1\\))>>")
        self.assert_refused(document.tobytes(), "scripts or embedded files")

        document = pymupdf.open(stream=make_pdf(), filetype="pdf")
        document.embfile_add("payload.exe", b"MZ")
        self.assert_refused(document.tobytes(), "scripts or embedded files")

        document = pymupdf.open()
        for _ in range(21):
            document.new_page()
        self.assert_refused(document.tobytes(), "between 1 and 20 pages")

    @override_settings(MAX_PDF_BYTES=100)
    def test_refuses_empty_and_oversized_files(self):
        for data, message in ((b"", "empty"), (b"x" * 101, "larger than")):
            with self.assertRaisesMessage(ValidationError, message):
                pdf.read_limited(upload(data))
