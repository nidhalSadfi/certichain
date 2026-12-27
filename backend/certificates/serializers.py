from django.core.exceptions import ValidationError as DjangoValidationError
from django.utils import timezone
from rest_framework import serializers

from students.models import Student

from . import pdf
from .models import Certificate, RevocationRecord
from .qr import verification_url


class RevocationSerializer(serializers.ModelSerializer):
    class Meta:
        model = RevocationRecord
        fields = ["reason", "transaction_hash", "block_number", "revoked_at"]


class CertificateSerializer(serializers.ModelSerializer):
    id = serializers.UUIDField(source="uuid")
    university_name = serializers.CharField(source="university.name")
    student_reference = serializers.CharField(source="student.student_reference")
    verification_url = serializers.SerializerMethodField()

    class Meta:
        model = Certificate
        fields = [
            "id",
            "reference_number",
            "holder_name",
            "student_reference",
            "university_name",
            "degree_title",
            "field_of_study",
            "graduation_date",
            "status",
            "sha256",
            "transaction_hash",
            "block_number",
            "failure_reason",
            "created_at",
            "issued_at",
            "verification_url",
        ]
        read_only_fields = fields

    def get_verification_url(self, certificate):
        return verification_url(certificate)


class CertificateDetailSerializer(CertificateSerializer):
    revocation = RevocationSerializer(allow_null=True, default=None)

    class Meta(CertificateSerializer.Meta):
        fields = [*CertificateSerializer.Meta.fields, "revocation"]
        read_only_fields = fields


class IssueSerializer(serializers.Serializer):
    student = serializers.PrimaryKeyRelatedField(queryset=Student.objects.none())
    degree_title = serializers.CharField(max_length=200)
    field_of_study = serializers.CharField(max_length=200)
    graduation_date = serializers.DateField()
    reference_number = serializers.CharField(max_length=60)
    document = serializers.FileField(required=False, allow_empty_file=True, use_url=False)

    def get_fields(self):
        fields = super().get_fields()
        # A university can only issue to its own students.
        fields["student"].queryset = Student.objects.filter(university=self.context["university"]).select_related(
            "university"
        )
        return fields

    def validate_graduation_date(self, value):
        if value > timezone.localdate():
            raise serializers.ValidationError("The graduation date cannot be in the future.")
        return value

    def validate_reference_number(self, value):
        if Certificate.objects.filter(university=self.context["university"], reference_number__iexact=value).exists():
            raise serializers.ValidationError("This reference number is already used.")
        return value

    def validate_document(self, upload):
        """Replace the upload by its validated bytes."""
        try:
            data = pdf.read_limited(upload)
            pdf.validate_pdf(data)
        except DjangoValidationError as error:
            raise serializers.ValidationError(error.messages) from error
        return data


class TransactionHashSerializer(serializers.Serializer):
    transaction_hash = serializers.RegexField(r"^0x[0-9a-fA-F]{64}$", required=False)


class RevokeSerializer(TransactionHashSerializer):
    reason = serializers.CharField(min_length=5, max_length=500)
