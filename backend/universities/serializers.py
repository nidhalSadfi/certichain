from rest_framework import serializers

from .models import University


class UniversitySerializer(serializers.ModelSerializer):
    class Meta:
        model = University
        fields = ["name", "registration_number", "official_email", "wallet_type", "wallet_address", "status", "created_at"]
        # Identity and wallet are what the platform approved, so the university cannot change them alone.
        read_only_fields = fields


class PublicUniversitySerializer(serializers.ModelSerializer):
    class Meta:
        model = University
        fields = ["name", "wallet_address"]
