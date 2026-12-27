from django.contrib import admin

from .models import Student


@admin.register(Student)
class StudentAdmin(admin.ModelAdmin):
    list_display = ["full_name", "student_reference", "university"]
    search_fields = ["full_name", "student_reference"]
    list_select_related = ["university"]
    raw_id_fields = ["user"]
