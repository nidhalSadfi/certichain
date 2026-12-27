from django.conf import settings
from django.db import models


class Student(models.Model):
    """A person's enrolment at one university. One account can hold enrolments at several universities."""

    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="enrolments")
    university = models.ForeignKey("universities.University", on_delete=models.PROTECT, related_name="students")
    student_reference = models.CharField(max_length=50)
    full_name = models.CharField(max_length=200)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["full_name", "id"]
        constraints = [
            models.UniqueConstraint(fields=["university", "student_reference"], name="student_reference_unique"),
            models.UniqueConstraint(fields=["university", "user"], name="student_user_unique"),
        ]

    def __str__(self):
        return f"{self.full_name} ({self.student_reference})"
