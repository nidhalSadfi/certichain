from django.contrib import admin, messages

from blockchain.exceptions import BlockchainError

from . import services
from .models import University


@admin.register(University)
class UniversityAdmin(admin.ModelAdmin):
    list_display = ["name", "registration_number", "official_email", "wallet_type", "wallet_address", "status"]
    list_filter = ["status", "wallet_type"]
    search_fields = ["name", "registration_number", "official_email"]
    # The status must change together with the on-chain permission, so it is only set by the actions below.
    readonly_fields = ["admin", "status", "wallet_type", "wallet_address", "created_at"]
    actions = ["approve", "suspend"]

    def has_add_permission(self, request):
        return False

    def has_delete_permission(self, request, obj=None):
        return False  # its wallet would stay authorized on the blockchain: suspend it instead

    def _apply(self, request, queryset, action, done):
        for university in queryset:
            try:
                action(university)
                self.message_user(request, f"{university}: {done}.", messages.SUCCESS)
            except BlockchainError as error:
                self.message_user(request, f"{university}: {error}", messages.ERROR)

    @admin.action(description="Approve and authorize the wallet on the blockchain", permissions=["change"])
    def approve(self, request, queryset):
        self._apply(request, queryset, services.approve, "approved")

    @admin.action(description="Suspend and withdraw the wallet's authorization", permissions=["change"])
    def suspend(self, request, queryset):
        self._apply(request, queryset, services.suspend, "suspended")
