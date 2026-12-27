from django.core.exceptions import ValidationError as DjangoValidationError
from rest_framework import serializers
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from certificates.pdf import read_limited

from .models import VerificationLog
from .services import verify


class UploadSerializer(serializers.Serializer):
    document = serializers.FileField(allow_empty_file=True)

    def validate_document(self, upload):
        # Only hashed, never opened or stored, so any file type is safe here: a wrong one simply will not match.
        try:
            return read_limited(upload)
        except DjangoValidationError as error:
            raise serializers.ValidationError(error.messages) from error


class VerifyView(APIView):
    """GET checks the registry's copy. POST checks a document supplied by the verifier. No account needed."""

    authentication_classes = []
    permission_classes = [AllowAny]
    throttle_scope = "verify"

    def get(self, request, certificate_id):
        from_qr = request.query_params.get("source") == "qr"
        return Response(verify(certificate_id, VerificationLog.Source.QR if from_qr else VerificationLog.Source.LINK))

    def post(self, request, certificate_id):
        serializer = UploadSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        return Response(verify(certificate_id, VerificationLog.Source.UPLOAD, serializer.validated_data["document"]))
