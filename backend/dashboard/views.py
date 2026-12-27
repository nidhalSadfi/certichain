from datetime import timedelta

from django.db.models import CharField, Count, F, Value
from django.db.models.functions import TruncDate
from django.utils import timezone
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.permissions import IsStudent, IsUniversity
from certificates.models import Certificate, RevocationRecord
from certificates.serializers import CertificateSerializer
from config.pagination import StandardPagination
from verification.models import VerificationLog

DAYS = 14


def counts(queryset, field, choices):
    found = dict(queryset.order_by().values_list(field).annotate(Count("pk")))
    return {value: found.get(value, 0) for value in choices.values}


class UniversityDashboardView(APIView):
    permission_classes = [IsUniversity]

    def get(self, request):
        university = request.user.university
        certificates = Certificate.objects.filter(university=university)
        checks = VerificationLog.objects.filter(certificate__university=university)
        today = timezone.localdate()
        start = today - timedelta(days=DAYS - 1)
        per_day = dict(
            checks.filter(verified_at__date__gte=start)
            .order_by()
            .annotate(day=TruncDate("verified_at"))
            .values_list("day")
            .annotate(Count("pk"))
        )
        days = [start + timedelta(days=offset) for offset in range(DAYS)]
        recent = certificates.select_related("university", "student").order_by("-created_at")[:5]
        return Response(
            {
                "students": university.students.count(),
                "certificates": counts(certificates, "status", Certificate.Status),
                "verifications": {
                    "total": checks.count(),
                    "by_result": counts(checks, "result", VerificationLog.Result),
                    "by_source": counts(checks, "source", VerificationLog.Source),
                    "per_day": [{"date": day, "count": per_day.get(day, 0)} for day in days],
                },
                "recent_certificates": CertificateSerializer(recent, many=True).data,
            }
        )


class StudentDashboardView(APIView):
    permission_classes = [IsStudent]

    def get(self, request):
        certificates = Certificate.objects.filter(
            student__user=request.user, status__in=[Certificate.Status.ISSUED, Certificate.Status.REVOKED]
        )
        return Response(
            {
                "enrolments": list(
                    request.user.enrolments.values(
                        "full_name", "student_reference", university_name=F("university__name")
                    )
                ),
                "issued": certificates.filter(status=Certificate.Status.ISSUED).count(),
                "revoked": certificates.filter(status=Certificate.Status.REVOKED).count(),
                "verifications": VerificationLog.objects.filter(certificate__in=certificates).count(),
            }
        )


class HistoryView(APIView):
    """Every issuance and revocation of the university, newest first, with its blockchain transaction."""

    permission_classes = [IsUniversity]

    def get(self, request):
        university = request.user.university
        issued = (
            Certificate.objects.filter(university=university, issued_at__isnull=False)
            .order_by()
            .values(
                event=Value("ISSUED", CharField()),
                at=F("issued_at"),
                tx=F("transaction_hash"),
                block=F("block_number"),
                certificate_uuid=F("uuid"),
                reference=F("reference_number"),
                holder=F("holder_name"),
                note=Value("", CharField()),
            )
        )
        revoked = (
            RevocationRecord.objects.filter(university=university)
            .order_by()
            .values(
                event=Value("REVOKED", CharField()),
                at=F("revoked_at"),
                tx=F("transaction_hash"),
                block=F("block_number"),
                certificate_uuid=F("certificate__uuid"),
                reference=F("certificate__reference_number"),
                holder=F("certificate__holder_name"),
                note=F("reason"),
            )
        )
        paginator = StandardPagination()
        page = paginator.paginate_queryset(issued.union(revoked, all=True).order_by("-at", "event"), request)
        return paginator.get_paginated_response(page)
