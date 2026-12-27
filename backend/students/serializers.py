from django.db import transaction
from rest_framework import serializers

from accounts.models import User

from .models import Student


class StudentSerializer(serializers.ModelSerializer):
    email = serializers.EmailField(source="user.email", max_length=150)
    account_status = serializers.CharField(source="user.status", read_only=True)
    certificate_count = serializers.IntegerField(read_only=True)

    class Meta:
        model = Student
        fields = ["id", "full_name", "student_reference", "email", "account_status", "certificate_count", "created_at"]

    def get_fields(self):
        fields = super().get_fields()
        if self.instance is not None:
            fields["email"].read_only = True  # the address identifies the account, so it is fixed once created
        return fields

    def validate_student_reference(self, value):
        clash = Student.objects.filter(university=self.context["university"], student_reference__iexact=value)
        if self.instance:
            clash = clash.exclude(pk=self.instance.pk)
        if clash.exists():
            raise serializers.ValidationError("Another student already has this student ID.")
        return value

    def validate_email(self, value):
        value = value.lower()
        user = User.objects.filter(email=value).first()
        if user and user.role != User.Role.STUDENT:
            raise serializers.ValidationError("This address belongs to an account that is not a student.")
        if user and user.enrolments.filter(university=self.context["university"]).exists():
            raise serializers.ValidationError("This student is already registered.")
        return value

    @transaction.atomic
    def create(self, data):
        email = data.pop("user")["email"]
        user = User.objects.filter(email=email).first()
        if user is None:
            # No password yet: the student chooses one through the activation link.
            user = User.objects.create_user(
                username=email, email=email, password=None, role=User.Role.STUDENT, status=User.Status.PENDING
            )
        return Student.objects.create(user=user, university=self.context["university"], **data)
