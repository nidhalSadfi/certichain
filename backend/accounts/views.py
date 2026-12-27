import logging

from django.contrib.auth import authenticate, login, logout, update_session_auth_hash
from django.utils.decorators import method_decorator
from django.views.decorators.csrf import csrf_protect
from rest_framework import status
from rest_framework.exceptions import ValidationError
from rest_framework.generics import RetrieveUpdateAPIView
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from . import links
from .models import User
from .serializers import (
    ChangePasswordSerializer,
    EmailSerializer,
    LoginSerializer,
    SetPasswordSerializer,
    UniversityRegistrationSerializer,
    UserSerializer,
    check_password,
)

logger = logging.getLogger("certichain.accounts")


@method_decorator(csrf_protect, name="dispatch")
class AnonymousView(APIView):
    """Base for forms used while signed out. DRF only checks CSRF for signed-in users, so it is added here."""

    permission_classes = [AllowAny]


class RegisterUniversityView(AnonymousView):
    throttle_scope = "register"

    def post(self, request):
        serializer = UniversityRegistrationSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = serializer.save()
        logger.info("University registration: user %s", user.pk)
        login(request, user)
        return Response(UserSerializer(user).data, status=status.HTTP_201_CREATED)


class LoginView(AnonymousView):
    throttle_scope = "login"

    def post(self, request):
        serializer = LoginSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        name = serializer.validated_data["login"].strip()
        if "@" in name:
            name = User.objects.filter(email=name.lower()).values_list("username", flat=True).first() or name
        user = authenticate(request, username=name, password=serializer.validated_data["password"])
        if user is None:
            logger.warning("Failed login")
            raise ValidationError({"detail": "The username or password is incorrect, or the account is not active."})
        login(request, user)
        return Response(UserSerializer(user).data)


class LogoutView(APIView):
    def post(self, request):
        logout(request)
        return Response(status=status.HTTP_204_NO_CONTENT)


class SessionView(APIView):
    """Tells the frontend who is signed in, or that nobody is."""

    permission_classes = [AllowAny]

    def get(self, request):
        return Response({"user": UserSerializer(request.user).data if request.user.is_authenticated else None})


class MeView(RetrieveUpdateAPIView):
    serializer_class = UserSerializer
    http_method_names = ["get", "patch"]

    def get_object(self):
        return self.request.user


class ChangePasswordView(APIView):
    def post(self, request):
        serializer = ChangePasswordSerializer(data=request.data, context={"request": request})
        serializer.is_valid(raise_exception=True)
        request.user.set_password(serializer.validated_data["new_password"])
        request.user.save(update_fields=["password"])
        update_session_auth_hash(request, request.user)
        return Response(status=status.HTTP_204_NO_CONTENT)


class RequestLinkView(AnonymousView):
    """Sends an activation or reset link. The answer never reveals whether the address is known."""

    throttle_scope = "login"

    def post(self, request):
        serializer = EmailSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = (
            User.objects.filter(email=serializer.validated_data["email"].lower())
            .exclude(status=User.Status.SUSPENDED)
            .first()
        )
        if user:
            links.send_link(user)
        return Response({"detail": "If an account uses this address, a link has been sent to it."})


class SetPasswordView(AnonymousView):
    """Completes activation or a password reset from a one-time link."""

    throttle_scope = "login"

    def post(self, request):
        serializer = SetPasswordSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        user = links.resolve(data["uid"], data["token"])
        if user is None:
            raise ValidationError({"detail": "This link is invalid or has expired. Ask for a new one."})
        check_password(data["password"], user)
        user.set_password(data["password"])
        user.status = User.Status.ACTIVE
        user.save(update_fields=["password", "status"])
        login(request, user)
        return Response(UserSerializer(user).data)
