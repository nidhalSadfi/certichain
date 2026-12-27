import uuid

from django.db import models
from django.db.models import Q


def document_path(certificate, filename):
    # The uploaded file name is ignored on purpose.
    return f"certificates/{certificate.uuid}.pdf"


class StoredFile(models.Model):
    """A private file. See certificates/storage.py."""

    name = models.CharField(max_length=100, primary_key=True)
    content = models.BinaryField()
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return self.name


class Certificate(models.Model):
    class Status(models.TextChoices):
        PENDING = "PENDING", "Awaiting blockchain confirmation"
        FAILED = "FAILED", "Blockchain registration failed"
        ISSUED = "ISSUED", "Issued"
        REVOKED = "REVOKED", "Revoked"

    uuid = models.UUIDField(default=uuid.uuid4, unique=True, editable=False)
    student = models.ForeignKey("students.Student", on_delete=models.PROTECT, related_name="certificates")
    university = models.ForeignKey("universities.University", on_delete=models.PROTECT, related_name="certificates")
    holder_name = models.CharField(max_length=200, help_text="Name printed on the certificate when it was issued")
    reference_number = models.CharField(max_length=60)
    degree_title = models.CharField(max_length=200)
    field_of_study = models.CharField(max_length=200)
    graduation_date = models.DateField()
    document = models.FileField(upload_to=document_path)
    sha256 = models.CharField(max_length=64, unique=True)
    status = models.CharField(max_length=8, choices=Status, default=Status.PENDING)
    transaction_hash = models.CharField(max_length=66, blank=True)
    block_number = models.PositiveBigIntegerField(null=True, blank=True)
    failure_reason = models.CharField(max_length=255, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    issued_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at", "-id"]
        indexes = [
            models.Index(fields=["university", "status", "-created_at"]),
            models.Index(fields=["student", "status"]),
        ]
        constraints = [
            models.UniqueConstraint(fields=["university", "reference_number"], name="certificate_reference_unique"),
            models.CheckConstraint(condition=Q(sha256__regex=r"^[0-9a-f]{64}$"), name="certificate_sha256_format"),
            models.CheckConstraint(
                condition=Q(status__in=["PENDING", "FAILED"])
                | (Q(issued_at__isnull=False) & Q(transaction_hash__regex=r"^0x[0-9a-f]{64}$")),
                name="certificate_issued_has_transaction",
            ),
        ]

    def __str__(self):
        return f"{self.reference_number} - {self.holder_name}"

    @property
    def is_on_chain(self):
        return self.status in (self.Status.ISSUED, self.Status.REVOKED)


class RevocationRecord(models.Model):
    certificate = models.OneToOneField(Certificate, on_delete=models.PROTECT, related_name="revocation")
    university = models.ForeignKey("universities.University", on_delete=models.PROTECT, related_name="revocations")
    reason = models.CharField(max_length=500)
    transaction_hash = models.CharField(max_length=66)
    block_number = models.PositiveBigIntegerField()
    revoked_at = models.DateTimeField()

    class Meta:
        ordering = ["-revoked_at"]
