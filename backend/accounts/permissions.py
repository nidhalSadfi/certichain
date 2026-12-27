from rest_framework.permissions import BasePermission

from .models import User


class IsUniversity(BasePermission):
    message = "Only university administrators can do this."

    def has_permission(self, request, view):
        return bool(request.user.is_authenticated and request.user.role == User.Role.UNIVERSITY)


class IsApprovedUniversity(IsUniversity):
    message = "Your university must be approved by the platform before doing this."

    def has_permission(self, request, view):
        return super().has_permission(request, view) and request.user.university.is_approved


class IsStudent(BasePermission):
    message = "Only students can do this."

    def has_permission(self, request, view):
        return bool(request.user.is_authenticated and request.user.role == User.Role.STUDENT)
