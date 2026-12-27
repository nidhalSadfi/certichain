from django.http import FileResponse, HttpResponse
from django.utils.dateparse import parse_date
from rest_framework import mixins, status, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import ValidationError
from rest_framework.filters import OrderingFilter, SearchFilter
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from accounts.models import User
from accounts.permissions import IsApprovedUniversity
from blockchain.client import get_client
from blockchain.exceptions import BlockchainUnavailable, TransactionPending, TransactionRejected
from config.exceptions import Conflict

from . import services
from .models import Certificate
from .qr import qr_png
from .serializers import (
    CertificateDetailSerializer,
    CertificateSerializer,
    IssueSerializer,
    RevokeSerializer,
    TransactionHashSerializer,
)

UNIVERSITY_ONLY = {"create", "destroy", "register", "revoke"}


class CertificateViewSet(
    mixins.ListModelMixin, mixins.RetrieveModelMixin, mixins.DestroyModelMixin, viewsets.GenericViewSet
):
    """Universities see what they issued, students what they received. Anything else answers 404."""

    lookup_field = "uuid"
    lookup_value_converter = "uuid"
    filter_backends = [SearchFilter, OrderingFilter]
    search_fields = ["holder_name", "reference_number", "degree_title", "field_of_study", "student__student_reference"]
    ordering_fields = ["created_at", "issued_at", "graduation_date", "holder_name"]
    ordering = ["-created_at"]

    def get_permissions(self):
        return [IsApprovedUniversity()] if self.action in UNIVERSITY_ONLY else [IsAuthenticated()]

    def get_serializer_class(self):
        return CertificateSerializer if self.action == "list" else CertificateDetailSerializer

    def get_queryset(self):
        user = self.request.user
        certificates = Certificate.objects.select_related("university", "student", "revocation")
        if user.role == User.Role.UNIVERSITY:
            certificates = certificates.filter(university=user.university)
        elif user.role == User.Role.STUDENT:
            # Unfinished registrations are not certificates yet, so students do not see them.
            certificates = certificates.filter(
                student__user=user, status__in=[Certificate.Status.ISSUED, Certificate.Status.REVOKED]
            )
        else:
            return certificates.none()
        return self._filtered(certificates) if self.action == "list" else certificates

    def _filtered(self, certificates):
        params = self.request.query_params
        if wanted := params.get("status"):
            if wanted not in Certificate.Status.values:
                raise ValidationError({"status": "Unknown status."})
            certificates = certificates.filter(status=wanted)
        if student := params.get("student"):
            if not student.isdigit():
                raise ValidationError({"student": "Unknown student."})
            certificates = certificates.filter(student_id=student)
        for name, lookup in (("graduated_from", "gte"), ("graduated_to", "lte")):
            if value := params.get(name):
                try:
                    date = parse_date(value)
                except ValueError:
                    date = None
                if date is None:
                    raise ValidationError({name: "Use the format YYYY-MM-DD."})
                certificates = certificates.filter(**{f"graduation_date__{lookup}": date})
        return certificates

    def _answer(self, certificate, transaction=None, http_status=status.HTTP_200_OK):
        """`transaction` is set when the university's own wallet still has to sign."""
        certificate = self.get_queryset().get(pk=certificate.pk)
        return Response(
            {"certificate": self.get_serializer(certificate).data, "transaction": transaction}, status=http_status
        )

    def create(self, request):
        university = request.user.university
        serializer = IssueSerializer(data=request.data, context={"university": university})
        serializer.is_valid(raise_exception=True)
        data = dict(serializer.validated_data)
        certificate = services.create_certificate(data.pop("student"), upload_bytes=data.pop("document", None), data=data)
        transaction = None
        try:
            transaction = services.register(certificate)
        except (TransactionRejected, TransactionPending, BlockchainUnavailable):
            pass  # the record exists: its status says what happened, and it can be retried
        return self._answer(certificate, transaction, status.HTTP_201_CREATED)

    def perform_destroy(self, certificate):
        services.discard(certificate)

    @action(detail=True, methods=["post"])
    def register(self, request, uuid=None):
        """Retry a registration, or confirm one signed in the browser by sending its transaction hash."""
        serializer = TransactionHashSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        certificate = self.get_object()
        return self._answer(certificate, services.register(certificate, **serializer.validated_data))

    @action(detail=True, methods=["post"])
    def revoke(self, request, uuid=None):
        serializer = RevokeSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        certificate = self.get_object()
        return self._answer(certificate, services.revoke(certificate, **serializer.validated_data))

    @action(detail=True)
    def chain(self, request, uuid=None):
        """What the blockchain itself says about this certificate, read live."""
        certificate = self.get_object()
        client = get_client()
        entry = client.get_certificate(certificate.uuid)
        if entry is None:
            return Response({"registered": False, "contract_address": client.address})
        return Response(
            {
                "registered": True,
                "contract_address": client.address,
                "document_hash": entry.document_hash,
                "issuer": entry.issuer,
                "issued_at": entry.issued_at,
                "revoked": entry.revoked,
                "revoked_at": entry.revoked_at,
                "matches_database": entry.document_hash == certificate.sha256
                and entry.revoked == (certificate.status == Certificate.Status.REVOKED),
            }
        )

    @action(detail=True)
    def document(self, request, uuid=None):
        certificate = self.get_object()
        try:
            content = certificate.document.open("rb")
        except FileNotFoundError as error:
            raise Conflict("The stored document is missing.") from error
        return FileResponse(
            content,
            as_attachment="inline" not in request.query_params,
            filename=f"certificate-{certificate.uuid}.pdf",
            content_type="application/pdf",
        )

    @action(detail=True)
    def qr(self, request, uuid=None):
        certificate = self.get_object()
        if not certificate.is_on_chain:
            raise Conflict("The QR code is available once the certificate is on the blockchain.")
        response = HttpResponse(qr_png(certificate), content_type="image/png")
        if "download" in request.query_params:
            response["Content-Disposition"] = f'attachment; filename="qr-{certificate.uuid}.png"'
        return response
