from django.urls import path

from . import views

urlpatterns = [
    path("register/", views.RegisterUniversityView.as_view()),
    path("login/", views.LoginView.as_view()),
    path("logout/", views.LogoutView.as_view()),
    path("session/", views.SessionView.as_view()),
    path("me/", views.MeView.as_view()),
    path("change-password/", views.ChangePasswordView.as_view()),
    path("request-link/", views.RequestLinkView.as_view()),
    path("set-password/", views.SetPasswordView.as_view()),
]
