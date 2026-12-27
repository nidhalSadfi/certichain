from django.db.models import Count
from rest_framework import mixins, viewsets
from rest_framework.decorators import action
from rest_framework.filters import SearchFilter
from rest_framework.response import Response

from accounts import links
from accounts.models import User
from accounts.permissions import IsApprovedUniversity
from config.exceptions import Conflict

from .models import Student
from .serializers import StudentSerializer


class StudentViewSet(
    mixins.CreateModelMixin,
    mixins.ListModelMixin,
    mixins.RetrieveModelMixin,
    mixins.UpdateModelMixin,
    viewsets.GenericViewSet,
):
    """The signed-in university's own students."""

    permission_classes = [IsApprovedUniversity]
    serializer_class = StudentSerializer
    filter_backends = [SearchFilter]
    search_fields = ["full_name", "student_reference", "user__email"]
    http_method_names = ["get", "post", "patch"]

    def get_queryset(self):
        return (
            Student.objects.filter(university=self.request.user.university)
            .select_related("user")
            .annotate(certificate_count=Count("certificates"))
            .order_by("full_name", "id")
        )

    def get_serializer_context(self):
        return {**super().get_serializer_context(), "university": self.request.user.university}

    def create(self, request, *args, **kwargs):
        response = super().create(request, *args, **kwargs)
        user = User.objects.get(email=response.data["email"])
        if user.status == User.Status.PENDING:
            response.data["activation_link"] = self._send_activation(user)
        return response

    def _send_activation(self, user):
        """Email the link. It is also shown to the university, unless the account holds enrolments elsewhere:
        whoever has the link can open the account, and so read the other university's certificates."""
        links.send_link(user)
        shared = user.enrolments.exclude(university=self.request.user.university).exists()
        return None if shared else links.build_link(user)

    @action(detail=True, methods=["post"])
    def invite(self, request, pk=None):
        """Send the activation link again. Refused once the account is active, so it can never reset a password."""
        user = self.get_object().user
        if user.status != User.Status.PENDING:
            raise Conflict("This student has already activated their account.")
        return Response({"activation_link": self._send_activation(user)})
