from django.urls import path

from .views import ApprovedUniversityListView, MyUniversityView

urlpatterns = [
    path("", ApprovedUniversityListView.as_view()),
    path("me/", MyUniversityView.as_view()),
]
