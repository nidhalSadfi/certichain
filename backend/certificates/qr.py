from io import BytesIO

import qrcode
from django.conf import settings


def verification_url(certificate):
    return f"{settings.PUBLIC_BASE_URL}/verify/{certificate.uuid}"


def qr_png(certificate) -> bytes:
    """QR code of the public verification page. The src parameter only feeds the verification statistics."""
    code = qrcode.QRCode(error_correction=qrcode.constants.ERROR_CORRECT_M, box_size=10, border=4)
    code.add_data(f"{verification_url(certificate)}?src=qr")
    code.make(fit=True)
    buffer = BytesIO()
    code.make_image(fill_color="#0b1f3a", back_color="white").save(buffer, format="PNG")
    return buffer.getvalue()
