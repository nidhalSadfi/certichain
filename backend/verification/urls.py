from django.urls import path

from .views import VerifyView

urlpatterns = [path("<uuid:certificate_id>/", VerifyView.as_view())]
