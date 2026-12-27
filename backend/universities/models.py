from django.conf import settings
from django.db import models
from django.db.models import Q


class University(models.Model):
    class Status(models.TextChoices):
        PENDING = "PENDING", "Awaiting approval"
        APPROVED = "APPROVED", "Approved"
        SUSPENDED = "SUSPENDED", "Suspended"

    class WalletType(models.TextChoices):
        MANAGED = "MANAGED", "Encrypted wallet held by the server"
        EXTERNAL = "EXTERNAL", "The university's own wallet (MetaMask)"

    admin = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="university")
    name = models.CharField(max_length=200)
    registration_number = models.CharField(max_length=50, unique=True)
    official_email = models.EmailField(unique=True)
    wallet_type = models.CharField(max_length=10, choices=WalletType, default=WalletType.MANAGED)
    wallet_address = models.CharField(max_length=42, unique=True, null=True, blank=True)
    status = models.CharField(max_length=10, choices=Status, default=Status.PENDING, db_index=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name_plural = "universities"
        ordering = ["name"]
        constraints = [
            models.CheckConstraint(
                condition=Q(wallet_address__isnull=True) | Q(wallet_address__regex=r"^0x[0-9a-fA-F]{40}$"),
                name="university_wallet_format",
            ),
            models.CheckConstraint(
                condition=~Q(status="APPROVED") | Q(wallet_address__isnull=False), name="university_approved_has_wallet"
            ),
        ]

    def __str__(self):
        return self.name

    @property
    def is_approved(self):
        return self.status == self.Status.APPROVED

    @property
    def signs_on_server(self):
        return self.wallet_type == self.WalletType.MANAGED
