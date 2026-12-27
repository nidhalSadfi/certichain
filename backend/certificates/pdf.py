"""PDF validation, hashing and generation."""
import hashlib
import re
from html import escape

import pymupdf
from django.conf import settings
from django.core.exceptions import ValidationError

from .qr import qr_png

NAVY = (0.043, 0.122, 0.227)
CYAN = (0.055, 0.565, 0.659)
TEXT_STRING = re.compile(r"\((?:\\.|[^\\()])*\)", re.DOTALL)
ACTIVE_CONTENT = re.compile(r"/(JavaScript|JS|Launch|EmbeddedFiles?|RichMedia|XFA)\b")


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def read_limited(upload) -> bytes:
    """Read an uploaded file, refusing one that is empty or over the size limit."""
    if upload.size > settings.MAX_PDF_BYTES:
        raise ValidationError(f"The file is larger than {settings.MAX_PDF_BYTES // 1024 // 1024} MB.")
    data = upload.read(settings.MAX_PDF_BYTES + 1)
    if not data:
        raise ValidationError("The file is empty.")
    return data


def validate_pdf(data: bytes) -> None:
    """Accept only a real, readable PDF without active content. The browser's file type is never trusted."""
    if not data.startswith(b"%PDF-"):
        raise ValidationError("This is not a PDF file.")
    try:
        with pymupdf.open(stream=data, filetype="pdf") as document:
            if document.needs_pass:
                raise ValidationError("Password-protected PDF files are not accepted.")
            if not 1 <= document.page_count <= settings.MAX_PDF_PAGES:
                raise ValidationError(f"The PDF must have between 1 and {settings.MAX_PDF_PAGES} pages.")
            for page in document:
                page.get_text("text")  # fails on a corrupt page
            for xref in range(1, document.xref_length()):
                # Searching the whole object also finds scripts nested inside it. Text strings are ignored.
                if ACTIVE_CONTENT.search(TEXT_STRING.sub("", document.xref_object(xref, compressed=True))):
                    raise ValidationError("PDF files with scripts or embedded files are not accepted.")
    except ValidationError:
        raise
    except Exception as error:  # PyMuPDF raises several unrelated types on damaged files
        raise ValidationError("The PDF is damaged and cannot be read.") from error


def generate_pdf(certificate) -> bytes:
    """Draw a one-page diploma carrying the verification QR code."""
    document = pymupdf.open()
    page = document.new_page(width=842, height=595)
    page.draw_rect(pymupdf.Rect(22, 22, 820, 573), color=NAVY, width=2.2)
    page.draw_rect(pymupdf.Rect(29, 29, 813, 566), color=CYAN, width=0.6)

    def text(box, html, size, color="#0b1f3a", font="serif", align="center", extra=""):
        page.insert_htmlbox(
            pymupdf.Rect(*box),
            f'<p style="margin:0;text-align:{align};font-family:{font};font-size:{size}px;color:{color};{extra}">{html}</p>',
        )

    text((70, 58, 772, 100), escape(certificate.university.name), 24, extra="font-weight:bold;")
    page.draw_line((371, 108), (471, 108), color=CYAN, width=1.4)
    text((70, 128, 772, 150), "This is to certify that", 14, "#4a5b73")
    text((70, 156, 772, 212), escape(certificate.holder_name), 36)
    text((70, 220, 772, 242), "has successfully completed the requirements for the degree of", 14, "#4a5b73")
    text((70, 254, 772, 302), escape(certificate.degree_title), 25, extra="font-weight:bold;")
    text((70, 306, 772, 330), f"in {escape(certificate.field_of_study)}", 17)
    date = f"{certificate.graduation_date.day} {certificate.graduation_date:%B %Y}"
    text((70, 348, 772, 370), f"Conferred on {date}", 14, "#4a5b73")

    details = [
        ("Reference number", certificate.reference_number),
        ("Student ID", certificate.student.student_reference),
        ("Certificate ID", str(certificate.uuid)),
    ]
    for row, (label, value) in enumerate(details):
        top = 448 + row * 30
        text((62, top, 420, top + 12), label, 9, "#4a5b73", "sans-serif", "left")
        text((62, top + 11, 420, top + 27), escape(value), 11, "#0b1f3a", "sans-serif", "left")

    page.insert_image(pymupdf.Rect(688, 428, 780, 520), stream=qr_png(certificate))
    text((636, 523, 806, 552), "Scan to verify on CertiChain", 9, "#4a5b73", "sans-serif", "center")

    document.set_metadata({"title": f"Certificate {certificate.reference_number}", "producer": "CertiChain"})
    document.subset_fonts()
    data = document.tobytes(garbage=3, deflate=True)
    document.close()
    return data
