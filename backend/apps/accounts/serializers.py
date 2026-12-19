from django.contrib.auth import get_user_model
from rest_framework import serializers
from rest_framework_simplejwt.serializers import TokenObtainPairSerializer

from .models import Permission, Role, RoleCode

User = get_user_model()


class PermissionSerializer(serializers.ModelSerializer):
    class Meta:
        model = Permission
        fields = ["id", "code", "name", "module", "description"]


class RoleSerializer(serializers.ModelSerializer):
    permissions = PermissionSerializer(many=True, read_only=True)

    class Meta:
        model = Role
        fields = ["id", "code", "name", "description", "permissions"]


class UserProfileSerializer(serializers.ModelSerializer):
    role_code = serializers.CharField(read_only=True)
    role_name = serializers.CharField(source="role.name", read_only=True, default=None)
    has_pin = serializers.BooleanField(read_only=True)

    class Meta:
        model = User
        fields = [
            "id",
            "email",
            "username",
            "first_name",
            "last_name",
            "phone",
            "role",
            "role_code",
            "role_name",
            "has_pin",
            "is_active",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["id", "email", "username", "role", "has_pin", "is_active", "created_at", "updated_at"]


class UserManageSerializer(serializers.ModelSerializer):
    password = serializers.CharField(write_only=True, required=False, min_length=8)
    role_code = serializers.CharField(read_only=True)
    role_name = serializers.CharField(source="role.name", read_only=True, default=None)
    has_pin = serializers.BooleanField(read_only=True)

    class Meta:
        model = User
        fields = [
            "id",
            "email",
            "username",
            "first_name",
            "last_name",
            "phone",
            "role",
            "role_code",
            "role_name",
            "has_pin",
            "is_active",
            "password",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["id", "has_pin", "created_at", "updated_at"]

    def validate(self, attrs):
        request = self.context.get("request")
        if self.instance and request and not request.user.has_role(RoleCode.SUPER_ADMIN):
            if self.instance.is_superuser or self.instance.role_code == RoleCode.SUPER_ADMIN:
                raise serializers.ValidationError("Only a Super Admin can modify a Super Admin account.")
        return attrs

    def validate_role(self, value):
        request = self.context.get("request")
        if (
            value
            and value.code == RoleCode.SUPER_ADMIN
            and request
            and not request.user.has_role(RoleCode.SUPER_ADMIN)
        ):
            raise serializers.ValidationError("Only a Super Admin can assign the Super Admin role.")
        return value

    def create(self, validated_data):
        password = validated_data.pop("password", None)
        if not password:
            raise serializers.ValidationError({"password": "Password is required when creating a user."})
        return User.objects.create_user(password=password, **validated_data)

    def update(self, instance, validated_data):
        password = validated_data.pop("password", None)
        for attr, value in validated_data.items():
            setattr(instance, attr, value)
        if password:
            instance.set_password(password)
        instance.save()
        return instance


class CustomTokenObtainPairSerializer(TokenObtainPairSerializer):
    def validate(self, attrs):
        data = super().validate(attrs)
        data["user"] = UserProfileSerializer(self.user).data
        return data


class LogoutSerializer(serializers.Serializer):
    refresh = serializers.CharField()


class PinLoginSerializer(serializers.Serializer):
    user_id = serializers.IntegerField(required=False)
    email = serializers.EmailField(required=False)
    pin = serializers.CharField(min_length=4, max_length=4)

    def validate_pin(self, value: str) -> str:
        if not value.isdigit() or len(value) != 4:
            raise serializers.ValidationError("PIN must be exactly 4 digits.")
        return value

    def validate(self, attrs):
        if not attrs.get("user_id") and not attrs.get("email"):
            raise serializers.ValidationError("Select a staff member or provide email.")
        return attrs


class SetPinSerializer(serializers.Serializer):
    pin = serializers.CharField(min_length=4, max_length=4, allow_blank=True)

    def validate_pin(self, value: str) -> str:
        if value and (not value.isdigit() or len(value) != 4):
            raise serializers.ValidationError("PIN must be exactly 4 digits.")
        return value
