from django.contrib import admin

from .models import Certificate, RevocationRecord


class ReadOnlyAdmin(admin.ModelAdmin):
    """Certificates change only through the services, which keep the database and blockchain in step."""

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(Certificate)
class CertificateAdmin(ReadOnlyAdmin):
    list_display = ["reference_number", "holder_name", "university", "status", "issued_at"]
    list_filter = ["status", "university"]
    search_fields = ["reference_number", "holder_name", "uuid", "sha256"]
    list_select_related = ["university"]
    exclude = ["document"]


@admin.register(RevocationRecord)
class RevocationAdmin(ReadOnlyAdmin):
    list_display = ["certificate", "university", "revoked_at"]
