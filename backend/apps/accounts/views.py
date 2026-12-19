from django.contrib.auth import get_user_model
from django_filters.rest_framework import DjangoFilterBackend
from drf_spectacular.utils import extend_schema
from rest_framework import filters, status, viewsets
from rest_framework.decorators import action
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.exceptions import PermissionDenied
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle
from rest_framework.views import APIView
from rest_framework_simplejwt.exceptions import TokenError
from rest_framework_simplejwt.tokens import RefreshToken
from rest_framework_simplejwt.views import TokenObtainPairView, TokenRefreshView

from apps.core.audit import log_audit_event

from .models import Role, RoleCode
from .permissions import IsAdminOrAbove, IsStaffOrAbove
from .serializers import (
    CustomTokenObtainPairSerializer,
    LogoutSerializer,
    PinLoginSerializer,
    RoleSerializer,
    SetPinSerializer,
    UserManageSerializer,
    UserProfileSerializer,
)

User = get_user_model()


class LoginView(TokenObtainPairView):
    """Authenticate user with email & password and issue JWT access/refresh tokens."""

    permission_classes = [AllowAny]
    serializer_class = CustomTokenObtainPairSerializer
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "login"

    def post(self, request, *args, **kwargs):
        response = super().post(request, *args, **kwargs)
        if response.status_code == status.HTTP_200_OK:
            user_data = response.data.get("user", {})
            user = User.objects.filter(id=user_data.get("id")).first()
            if user:
                log_audit_event(
                    user=user,
                    action="LOGIN",
                    model_name="User",
                    object_id=user.id,
                    object_repr=str(user),
                    request=request,
                )
        return response


class PinUsersView(APIView):
    """Return active users who have a 4-digit PIN enabled (non-sensitive display fields only)."""

    permission_classes = [AllowAny]
    authentication_classes = []

    def get(self, request):
        users = (
            User.objects.select_related("role")
            .filter(is_active=True)
            .exclude(pin_hash="")
            .order_by("first_name", "email")
        )
        return Response(
            [
                {
                    "id": u.id,
                    "display_name": u.get_full_name() or u.first_name or u.email.split("@")[0],
                    "role_code": u.role_code,
                    "role_name": u.role.name if u.role else ("Super Admin" if u.is_superuser else "Staff"),
                }
                for u in users
            ]
        )


class PinLoginView(APIView):
    """Authenticate a staff member or owner with a 4-digit PIN and issue JWT tokens."""

    permission_classes = [AllowAny]
    authentication_classes = []
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "login"

    @extend_schema(request=PinLoginSerializer)
    def post(self, request):
        serializer = PinLoginSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        d = serializer.validated_data

        qs = User.objects.select_related("role").filter(is_active=True)
        if d.get("user_id"):
            user = qs.filter(id=d["user_id"]).first()
        else:
            user = qs.filter(email__iexact=d["email"]).first()

        if not user or not user.check_pin(d["pin"]):
            return Response(
                {"detail": "Invalid 4-digit PIN."},
                status=status.HTTP_401_UNAUTHORIZED,
            )

        refresh = RefreshToken.for_user(user)
        log_audit_event(
            user=user,
            action="LOGIN",
            model_name="User",
            object_id=user.id,
            object_repr=f"{user} (PIN)",
            request=request,
        )
        return Response(
            {
                "access": str(refresh.access_token),
                "refresh": str(refresh),
                "user": UserProfileSerializer(user).data,
            }
        )


class RefreshTokenView(TokenRefreshView):
    """Refresh an expired JWT access token using a valid refresh token."""

    permission_classes = [AllowAny]


class LogoutView(APIView):
    """Blacklist the provided refresh token to log out the current session."""

    permission_classes = [IsAuthenticated]

    @extend_schema(request=LogoutSerializer, responses={205: None})
    def post(self, request):
        serializer = LogoutSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            token = RefreshToken(serializer.validated_data["refresh"])
            token.blacklist()
        except TokenError:
            return Response(
                {"detail": "Invalid or expired refresh token."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        log_audit_event(
            user=request.user,
            action="LOGOUT",
            model_name="User",
            object_id=request.user.id,
            object_repr=str(request.user),
            request=request,
        )
        return Response(status=status.HTTP_205_RESET_CONTENT)


class MeView(APIView):
    """Retrieve or update the currently authenticated user's profile."""

    permission_classes = [IsAuthenticated]

    @extend_schema(responses=UserProfileSerializer)
    def get(self, request):
        return Response(UserProfileSerializer(request.user).data)

    @extend_schema(request=UserProfileSerializer, responses=UserProfileSerializer)
    def patch(self, request):
        serializer = UserProfileSerializer(request.user, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(serializer.data)


class RoleViewSet(viewsets.ReadOnlyModelViewSet):
    """List available system roles and their permissions."""

    queryset = Role.objects.prefetch_related("permissions").all()
    serializer_class = RoleSerializer
    permission_classes = [IsStaffOrAbove]
    pagination_class = None


class UserViewSet(viewsets.ModelViewSet):
    """Manage system users and role assignments (Admin & Super Admin only)."""

    queryset = User.objects.select_related("role").all()
    serializer_class = UserManageSerializer
    permission_classes = [IsAdminOrAbove]
    filter_backends = [DjangoFilterBackend, filters.SearchFilter, filters.OrderingFilter]
    filterset_fields = ["is_active", "role__code"]
    search_fields = ["email", "username", "first_name", "last_name", "phone"]
    ordering_fields = ["id", "email", "created_at"]

    def perform_destroy(self, instance):
        if (instance.is_superuser or instance.role_code == RoleCode.SUPER_ADMIN) and not self.request.user.has_role(RoleCode.SUPER_ADMIN):
            raise PermissionDenied("Only a Super Admin can delete a Super Admin account.")
        super().perform_destroy(instance)

    @extend_schema(request=SetPinSerializer)
    @action(detail=True, methods=["post"], url_path="set-pin", permission_classes=[IsAdminOrAbove])
    def set_pin(self, request, pk=None):
        user = self.get_object()
        if (user.is_superuser or user.role_code == RoleCode.SUPER_ADMIN) and not request.user.has_role(RoleCode.SUPER_ADMIN):
            raise PermissionDenied("Only a Super Admin can change a Super Admin PIN.")
        serializer = SetPinSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        pin = serializer.validated_data["pin"]
        if pin:
            user.set_pin(pin)
        else:
            user.pin_hash = ""
        user.save(update_fields=["pin_hash", "updated_at"])
        log_audit_event(
            user=request.user,
            action="UPDATE",
            model_name="User",
            object_id=user.id,
            object_repr=f"{user} (PIN {'set' if pin else 'cleared'})",
            request=request,
        )
        return Response(UserManageSerializer(user).data)

    def perform_create(self, serializer):
        user = serializer.save()
        log_audit_event(
            user=self.request.user,
            action="CREATE",
            model_name="User",
            object_id=user.id,
            object_repr=str(user),
            changes={"email": user.email, "role": user.role_code},
            request=self.request,
        )

    def perform_update(self, serializer):
        before = {"role": serializer.instance.role_code, "is_active": serializer.instance.is_active}
        user = serializer.save()
        after = {"role": user.role_code, "is_active": user.is_active}
        log_audit_event(
            user=self.request.user,
            action="UPDATE",
            model_name="User",
            object_id=user.id,
            object_repr=str(user),
            changes={"before": before, "after": after},
            request=self.request,
        )
