"""Serves the static pages of frontend/public. They hold no data: everything comes from the REST API."""
from django.conf import settings
from django.http import FileResponse
from django.urls import path
from django.views.decorators.csrf import ensure_csrf_cookie
from django.views.decorators.http import require_safe


def page(route, filename):
    @require_safe
    @ensure_csrf_cookie
    def view(request, **kwargs):
        response = FileResponse(open(settings.FRONTEND_DIR / filename, "rb"), content_type="text/html; charset=utf-8")
        response["Cache-Control"] = "no-cache"
        return response

    return path(route, view)


urlpatterns = [
    page("", "index.html"),
    page("login", "login.html"),
    page("register", "register.html"),
    page("activate", "activate.html"),
    page("verify", "verify.html"),
    page("verify/<str:certificate_id>", "result.html"),
    page("university", "university/dashboard.html"),
    page("university/issue", "university/issue.html"),
    page("university/certificates", "university/certificates.html"),
    page("university/students", "university/students.html"),
    page("university/history", "university/history.html"),
    page("student", "student/dashboard.html"),
    page("certificates/<uuid:certificate_id>", "certificate.html"),
    page("profile", "profile.html"),
]
