from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError as DjangoValidationError
from django.db import transaction
from rest_framework import serializers

from universities.models import University
from universities.validators import normalize_wallet

from .models import User


def check_password(password, user, field="password"):
    try:
        validate_password(password, user)
    except DjangoValidationError as error:
        raise serializers.ValidationError({field: error.messages}) from error


class UserSerializer(serializers.ModelSerializer):
    university = serializers.SerializerMethodField()

    class Meta:
        model = User
        fields = ["id", "username", "email", "first_name", "last_name", "role", "status", "date_joined", "university"]
        read_only_fields = ["id", "username", "email", "role", "status", "date_joined"]

    def get_university(self, user):
        if user.role != User.Role.UNIVERSITY:
            return None
        university = user.university
        return {
            "name": university.name,
            "registration_number": university.registration_number,
            "official_email": university.official_email,
            "status": university.status,
            "wallet_type": university.wallet_type,
            "wallet_address": university.wallet_address,
        }


class UniversityRegistrationSerializer(serializers.Serializer):
    university_name = serializers.CharField(max_length=200)
    registration_number = serializers.CharField(max_length=50)
    official_email = serializers.EmailField()
    wallet_type = serializers.ChoiceField(choices=University.WalletType.choices)
    wallet_address = serializers.CharField(required=False, allow_blank=True)
    username = serializers.RegexField(r"^[\w.@+-]+$", max_length=150)
    password = serializers.CharField(write_only=True, trim_whitespace=False)

    def validate_official_email(self, value):
        value = value.lower()
        if User.objects.filter(email=value).exists() or University.objects.filter(official_email=value).exists():
            raise serializers.ValidationError("An account already uses this email address.")
        return value

    def validate_username(self, value):
        if User.objects.filter(username__iexact=value).exists():
            raise serializers.ValidationError("This username is taken.")
        return value

    def validate_registration_number(self, value):
        if University.objects.filter(registration_number__iexact=value).exists():
            raise serializers.ValidationError("This registration number is already registered.")
        return value

    def validate(self, data):
        if data["wallet_type"] == University.WalletType.EXTERNAL:
            try:
                address = normalize_wallet(data.get("wallet_address", ""))
            except DjangoValidationError as error:
                raise serializers.ValidationError({"wallet_address": error.messages}) from error
            if University.objects.filter(wallet_address=address).exists():
                raise serializers.ValidationError({"wallet_address": "This wallet belongs to another university."})
            data["wallet_address"] = address
        else:
            data["wallet_address"] = None  # created by the server on approval
        check_password(data["password"], User(username=data["username"], email=data["official_email"]))
        return data

    @transaction.atomic
    def create(self, data):
        user = User.objects.create_user(
            username=data["username"],
            email=data["official_email"],
            password=data["password"],
            role=User.Role.UNIVERSITY,
        )
        University.objects.create(
            admin=user,
            name=data["university_name"],
            registration_number=data["registration_number"],
            official_email=data["official_email"],
            wallet_type=data["wallet_type"],
            wallet_address=data["wallet_address"],
        )
        return user


class LoginSerializer(serializers.Serializer):
    login = serializers.CharField()
    password = serializers.CharField(trim_whitespace=False)


class SetPasswordSerializer(serializers.Serializer):
    uid = serializers.CharField()
    token = serializers.CharField()
    password = serializers.CharField(trim_whitespace=False)


class ChangePasswordSerializer(serializers.Serializer):
    current_password = serializers.CharField(trim_whitespace=False)
    new_password = serializers.CharField(trim_whitespace=False)

    def validate(self, data):
        user = self.context["request"].user
        if not user.check_password(data["current_password"]):
            raise serializers.ValidationError({"current_password": "This is not your current password."})
        check_password(data["new_password"], user, "new_password")
        return data


class EmailSerializer(serializers.Serializer):
    email = serializers.EmailField()
