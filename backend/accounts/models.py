from django.contrib.auth.models import AbstractUser
from django.db import models


class User(AbstractUser):
    class Role(models.TextChoices):
        PLATFORM = "PLATFORM", "Platform operator"
        UNIVERSITY = "UNIVERSITY", "University administrator"
        STUDENT = "STUDENT", "Student"

    class Status(models.TextChoices):
        PENDING = "PENDING", "Awaiting activation"
        ACTIVE = "ACTIVE", "Active"
        SUSPENDED = "SUSPENDED", "Suspended"

    email = models.EmailField(unique=True)
    role = models.CharField(max_length=12, choices=Role, default=Role.PLATFORM)
    status = models.CharField(max_length=10, choices=Status, default=Status.ACTIVE)

    class Meta:
        constraints = [
            models.CheckConstraint(condition=models.Q(role__in=["PLATFORM", "UNIVERSITY", "STUDENT"]), name="user_role_valid"),
            models.CheckConstraint(condition=models.Q(status__in=["PENDING", "ACTIVE", "SUSPENDED"]), name="user_status_valid"),
        ]

    # Replaces Django's is_active column, so that the account status has a single source.
    @property
    def is_active(self):
        return self.status == self.Status.ACTIVE

    def save(self, *args, **kwargs):
        self.email = self.email.strip().lower()
        super().save(*args, **kwargs)
