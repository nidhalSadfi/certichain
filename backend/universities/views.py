from rest_framework.generics import ListAPIView, RetrieveAPIView
from rest_framework.permissions import AllowAny

from accounts.permissions import IsUniversity

from .models import University
from .serializers import PublicUniversitySerializer, UniversitySerializer


class ApprovedUniversityListView(ListAPIView):
    """Public directory: lets anyone check which wallet belongs to which university."""

    permission_classes = [AllowAny]
    throttle_scope = "verify"
    serializer_class = PublicUniversitySerializer
    queryset = University.objects.filter(status=University.Status.APPROVED)


class MyUniversityView(RetrieveAPIView):
    permission_classes = [IsUniversity]
    serializer_class = UniversitySerializer

    def get_object(self):
        return self.request.user.university
