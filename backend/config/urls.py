from django.contrib import admin
from django.urls import include, path

urlpatterns = [
    path("admin/", admin.site.urls),
    path("api/auth/", include("accounts.urls")),
    path("api/universities/", include("universities.urls")),
    path("api/students/", include("students.urls")),
    path("api/certificates/", include("certificates.urls")),
    path("api/verification/", include("verification.urls")),
    path("api/dashboard/", include("dashboard.urls")),
    path("api/blockchain/", include("blockchain.urls")),
    path("", include("config.frontend")),
]
