import redis
from django.conf import settings
from django.db import connection, transaction
from django.utils import timezone
from django_filters.rest_framework import DjangoFilterBackend
from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import extend_schema
from rest_framework import filters, status, viewsets
from rest_framework.decorators import action
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.models import RoleCode
from apps.accounts.permissions import HasAllowedRole, ReadAllStaffWriteAdminOrAbove

from .audit import log_audit_event
from .models import AuditLog, BusinessProfile, BusinessSettings, FinancialYear
from .serializers import (
    AuditLogSerializer,
    BusinessProfileSerializer,
    BusinessSettingsSerializer,
    FinancialYearSerializer,
)


class HealthCheckView(APIView):
    """
    System health check endpoint verifying PostgreSQL and Redis connectivity.
    """

    permission_classes = [AllowAny]
    authentication_classes = []

    @extend_schema(responses={200: OpenApiTypes.OBJECT, 503: OpenApiTypes.OBJECT})
    def get(self, request):
        checks = {
            "database": {"status": "ok"},
            "redis": {"status": "ok"},
        }
        overall_healthy = True

        try:
            with connection.cursor() as cursor:
                cursor.execute("SELECT 1;")
                cursor.fetchone()
        except Exception as exc:
            overall_healthy = False
            checks["database"] = {"status": "error", "detail": str(exc)}

        if getattr(settings, "REDIS_ENABLED", True):
            try:
                client = redis.from_url(settings.REDIS_URL, socket_connect_timeout=2)
                client.ping()
            except Exception as exc:
                overall_healthy = False
                checks["redis"] = {"status": "error", "detail": str(exc)}
        else:
            checks["redis"] = {"status": "skipped", "detail": "Local cache mode"}

        payload = {
            "status": "healthy" if overall_healthy else "degraded",
            "service": "eknath-agro-tourism-api",
            "timestamp": timezone.now().isoformat(),
            "timezone": settings.TIME_ZONE,
            "checks": checks,
        }
        http_status = (
            status.HTTP_200_OK
            if overall_healthy
            else status.HTTP_503_SERVICE_UNAVAILABLE
        )
        return Response(payload, status=http_status)


class BusinessProfileViewSet(viewsets.ModelViewSet):
    """Manage business profile details (readable by all staff, editable by Admin/SuperAdmin)."""

    queryset = BusinessProfile.objects.select_related("settings").all()
    serializer_class = BusinessProfileSerializer
    permission_classes = [ReadAllStaffWriteAdminOrAbove]

    def perform_create(self, serializer):
        profile = serializer.save()
        BusinessSettings.objects.get_or_create(business_profile=profile)
        log_audit_event(
            user=self.request.user,
            action="CREATE",
            model_name="BusinessProfile",
            object_id=profile.id,
            object_repr=str(profile),
            request=self.request,
        )

    def perform_update(self, serializer):
        before = {"business_name": serializer.instance.business_name, "gstin": serializer.instance.gstin}
        profile = serializer.save()
        after = {"business_name": profile.business_name, "gstin": profile.gstin}
        log_audit_event(
            user=self.request.user,
            action="UPDATE",
            model_name="BusinessProfile",
            object_id=profile.id,
            object_repr=str(profile),
            changes={"before": before, "after": after},
            request=self.request,
        )


class BusinessSettingsViewSet(viewsets.ModelViewSet):
    """Manage configurable business settings (invoice prefix, backup retention, currency)."""

    queryset = BusinessSettings.objects.select_related("business_profile").all()
    serializer_class = BusinessSettingsSerializer
    permission_classes = [ReadAllStaffWriteAdminOrAbove]

    def perform_update(self, serializer):
        before = {
            "invoice_prefix": serializer.instance.invoice_prefix,
            "backup_retention_days": serializer.instance.backup_retention_days,
        }
        obj = serializer.save()
        after = {
            "invoice_prefix": obj.invoice_prefix,
            "backup_retention_days": obj.backup_retention_days,
        }
        log_audit_event(
            user=self.request.user,
            action="UPDATE",
            model_name="BusinessSettings",
            object_id=obj.id,
            object_repr=str(obj),
            changes={"before": before, "after": after},
            request=self.request,
        )


class FinancialYearViewSet(viewsets.ModelViewSet):
    """Manage April–March financial years and select the active financial year."""

    queryset = FinancialYear.objects.all()
    serializer_class = FinancialYearSerializer
    permission_classes = [ReadAllStaffWriteAdminOrAbove]
    filter_backends = [DjangoFilterBackend, filters.OrderingFilter]
    filterset_fields = ["is_active"]
    ordering_fields = ["start_date", "code"]

    def perform_create(self, serializer):
        fy = serializer.save()
        log_audit_event(
            user=self.request.user,
            action="CREATE",
            model_name="FinancialYear",
            object_id=fy.id,
            object_repr=str(fy),
            request=self.request,
        )

    @action(detail=True, methods=["post"], url_path="activate")
    def activate(self, request, pk=None):
        """Atomically set this financial year as the single active financial year."""
        fy = self.get_object()
        with transaction.atomic():
            FinancialYear.objects.filter(is_active=True).exclude(pk=fy.pk).update(is_active=False)
            fy.is_active = True
            fy.save(update_fields=["is_active", "updated_at"])

        log_audit_event(
            user=request.user,
            action="ACTIVATE",
            model_name="FinancialYear",
            object_id=fy.id,
            object_repr=str(fy),
            request=request,
        )
        return Response(self.get_serializer(fy).data)


class AuditLogPermission(HasAllowedRole):
    allowed_roles = (RoleCode.SUPER_ADMIN, RoleCode.ADMIN, RoleCode.ACCOUNTANT)


class AuditLogViewSet(viewsets.ReadOnlyModelViewSet):
    """Immutable audit trail restricted to Super Admin, Administrator, and Accountant."""

    queryset = AuditLog.objects.select_related("user").all()
    serializer_class = AuditLogSerializer
    permission_classes = [AuditLogPermission]
    filter_backends = [DjangoFilterBackend, filters.SearchFilter, filters.OrderingFilter]
    filterset_fields = ["action", "model_name", "user"]
    search_fields = ["object_id", "object_repr", "user__email"]
    ordering_fields = ["created_at", "id"]
