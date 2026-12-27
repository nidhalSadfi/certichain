from django.db import models


class VerificationLog(models.Model):
    """One public check. Holds nothing about the person who made it, not even an IP address."""

    class Result(models.TextChoices):
        VALID = "VALID", "Valid"
        INVALID = "INVALID", "Invalid"
        TAMPERED = "TAMPERED", "Modified document"
        REVOKED = "REVOKED", "Revoked"
        NOT_FOUND = "NOT_FOUND", "Not found"

    class Source(models.TextChoices):
        QR = "QR", "QR code"
        LINK = "LINK", "Certificate ID or link"
        UPLOAD = "UPLOAD", "Uploaded document"

    certificate = models.ForeignKey(
        "certificates.Certificate", on_delete=models.SET_NULL, null=True, blank=True, related_name="verifications"
    )
    result = models.CharField(max_length=10, choices=Result)
    source = models.CharField(max_length=6, choices=Source)
    verified_at = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        ordering = ["-verified_at"]
        indexes = [models.Index(fields=["certificate", "-verified_at"])]
