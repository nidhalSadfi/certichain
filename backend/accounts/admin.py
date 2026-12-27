from django.contrib import admin
from django.contrib.auth.admin import UserAdmin

from .models import User


@admin.register(User)
class CertiChainUserAdmin(UserAdmin):
    list_display = ["username", "email", "role", "status", "date_joined"]
    list_filter = ["role", "status"]
    filter_horizontal = []
    fieldsets = [
        (None, {"fields": ["username", "password"]}),
        ("Identity", {"fields": ["first_name", "last_name", "email"]}),
        ("Access", {"fields": ["role", "status", "is_staff", "is_superuser"]}),
        ("Dates", {"fields": ["last_login", "date_joined"]}),
    ]
    add_fieldsets = [(None, {"fields": ["username", "email", "role", "password1", "password2"]})]
