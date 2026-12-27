from django.conf import settings
from rest_framework.throttling import ScopedRateThrottle


class ClientThrottle(ScopedRateThrottle):
    """Counts requests per visitor. X-Forwarded-For can be forged, so a trusted proxy header is preferred."""

    def get_ident(self, request):
        if settings.CLIENT_IP_HEADER:
            address = request.headers.get(settings.CLIENT_IP_HEADER)
            if address:
                return address
        return super().get_ident(request)
