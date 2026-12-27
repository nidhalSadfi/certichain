from django.urls import path

from .views import HistoryView, StudentDashboardView, UniversityDashboardView

urlpatterns = [
    path("university/", UniversityDashboardView.as_view()),
    path("student/", StudentDashboardView.as_view()),
    path("history/", HistoryView.as_view()),
]
