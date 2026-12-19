from decimal import Decimal
from django.utils import timezone
from django_filters.rest_framework import DjangoFilterBackend
from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import extend_schema
from rest_framework import filters, status, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import ValidationError
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.models import RoleCode
from apps.accounts.permissions import IsAdminOrAbove, IsStaffOrAbove, ReadAllStaffWriteAdminOrAbove
from apps.catalog.models import ServiceCategory
from apps.catalog.serializers import ServiceCategorySerializer
from apps.core.audit import log_audit_event
from apps.core.models import BusinessProfile

from .engine import calculate_line_gst, find_applicable_approved_rule, round_currency, round_invoice_total
from .models import GSTConfiguration, GSTRuleVersion, RuleApprovalStatus
from .serializers import (
    GSTApproveSerializer,
    GSTCalculateBatchSerializer,
    GSTConfigurationSerializer,
    GSTPreviewLineSerializer,
    GSTRuleVersionSerializer,
)


class GSTConfigurationViewSet(viewsets.ModelViewSet):
    """Manage GST service configurations, SAC codes, and place-of-supply rules."""

    queryset = GSTConfiguration.objects.select_related("service_category").all()
    serializer_class = GSTConfigurationSerializer
    permission_classes = [ReadAllStaffWriteAdminOrAbove]
    filter_backends = [DjangoFilterBackend, filters.SearchFilter, filters.OrderingFilter]
    filterset_fields = ["is_active", "service_category", "supply_classification", "place_of_supply_rule"]
    search_fields = ["code", "name", "sac_code"]
    ordering_fields = ["code", "name"]


class GSTRuleVersionViewSet(viewsets.ModelViewSet):
    """
    Manage effective-dated GST rule versions with compliance approval workflow.
    Only APPROVED rules are used in production GST calculations.
    """

    queryset = GSTRuleVersion.objects.select_related("configuration", "approved_by").all()
    serializer_class = GSTRuleVersionSerializer
    permission_classes = [ReadAllStaffWriteAdminOrAbove]
    filter_backends = [DjangoFilterBackend, filters.OrderingFilter]
    filterset_fields = ["configuration", "approval_status", "itc_eligible"]
    ordering_fields = ["effective_from", "version_number"]

    def perform_create(self, serializer):
        rule = serializer.save(
            created_by=self.request.user,
            approval_status=RuleApprovalStatus.DRAFT,
        )
        log_audit_event(
            user=self.request.user,
            action="CREATE",
            model_name="GSTRuleVersion",
            object_id=rule.id,
            object_repr=str(rule),
            request=self.request,
        )

    def perform_destroy(self, instance):
        if instance.approval_status == RuleApprovalStatus.APPROVED:
            raise ValidationError("Approved GST rules cannot be deleted. Retire the rule instead.")
        super().perform_destroy(instance)

    def perform_update(self, serializer):
        if serializer.instance.approval_status == RuleApprovalStatus.APPROVED:
            raise ValidationError("Approved GST rules cannot be edited. Create a new version instead.")
        rule = serializer.save()
        log_audit_event(
            user=self.request.user,
            action="UPDATE",
            model_name="GSTRuleVersion",
            object_id=rule.id,
            object_repr=str(rule),
            request=self.request,
        )

    @action(detail=True, methods=["post"], url_path="submit", permission_classes=[IsAdminOrAbove])
    def submit_for_approval(self, request, pk=None):
        rule = self.get_object()
        if rule.approval_status != RuleApprovalStatus.DRAFT:
            raise ValidationError("Only DRAFT rules can be submitted for approval.")
        rule.approval_status = RuleApprovalStatus.PENDING_APPROVAL
        rule.save(update_fields=["approval_status", "updated_at"])
        return Response(self.get_serializer(rule).data)

    @extend_schema(request=GSTApproveSerializer)
    @action(detail=True, methods=["post"], url_path="approve", permission_classes=[IsAdminOrAbove])
    def approve(self, request, pk=None):
        rule = self.get_object()
        legacy_unverified = rule.approval_status == RuleApprovalStatus.APPROVED and not rule.verified_by_ca
        if rule.approval_status not in (RuleApprovalStatus.DRAFT, RuleApprovalStatus.PENDING_APPROVAL) and not legacy_unverified:
            raise ValidationError(f"Rule in '{rule.approval_status}' status cannot be approved.")

        serializer = GSTApproveSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        reference = serializer.validated_data.get("legal_reference") or rule.legal_reference
        rule.legal_reference = reference.strip()
        rule.verified_by_ca = serializer.validated_data["verified_by_ca"]
        rule.approval_status = RuleApprovalStatus.APPROVED
        rule.approved_by = request.user
        rule.approved_at = timezone.now()
        rule.save(
            update_fields=["verified_by_ca", "legal_reference", "approval_status", "approved_by", "approved_at", "updated_at"]
        )
        log_audit_event(
            user=request.user,
            action="APPROVE",
            model_name="GSTRuleVersion",
            object_id=rule.id,
            object_repr=str(rule),
            changes={"gst_rate": str(rule.gst_rate), "effective_from": str(rule.effective_from)},
            request=request,
        )
        return Response(self.get_serializer(rule).data)

    @action(detail=True, methods=["post"], url_path="retire", permission_classes=[IsAdminOrAbove])
    def retire(self, request, pk=None):
        rule = self.get_object()
        rule.approval_status = RuleApprovalStatus.RETIRED
        rule.save(update_fields=["approval_status", "updated_at"])
        return Response(self.get_serializer(rule).data)


class GSTCalculatePreviewView(APIView):
    """Stateless GST calculation preview using approved rules and Place-of-Supply logic."""

    permission_classes = [IsStaffOrAbove]

    @extend_schema(request=GSTPreviewLineSerializer, responses={200: OpenApiTypes.OBJECT})
    def post(self, request):
        serializer = GSTPreviewLineSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        d = serializer.validated_data

        profile = BusinessProfile.objects.filter(is_active=True).first()
        biz_state_code = profile.state_code if profile else "27"

        config = None
        if d.get("configuration"):
            config = GSTConfiguration.objects.filter(pk=d["configuration"]).first()

        svc = None
        if d.get("service"):
            from apps.catalog.models import Service
            svc = Service.objects.select_related("category").filter(pk=d["service"]).first()

        svc_cat_id = d.get("service_category") or (svc.category_id if svc else None)
        sac_code = (d.get("sac_code") or "") or (svc.sac_code if svc else "")

        rule = find_applicable_approved_rule(
            configuration=config,
            service_category_id=svc_cat_id,
            sac_code=sac_code,
            unit_price=d["unit_price"],
        )

        is_overridden = bool(d.get("is_tax_overridden"))
        if is_overridden and not request.user.has_role(RoleCode.SUPER_ADMIN, RoleCode.ADMIN, RoleCode.MANAGER):
            raise ValidationError("Only a manager or administrator can preview a tax override.")

        result = calculate_line_gst(
            quantity=d["quantity"],
            unit_price=d["unit_price"],
            discount_amount=d["discount_amount"],
            gst_rate=d.get("gst_rate") if (is_overridden or rule is None) else None,
            is_tax_inclusive=d.get("is_tax_inclusive", True),
            business_state_code=biz_state_code,
            customer_state_code=d["customer_state_code"],
            customer_gstin=d.get("customer_gstin") or "",
            explicit_place_of_supply=d.get("explicit_place_of_supply") or None,
            place_of_supply_rule=rule.configuration.place_of_supply_rule if rule else d["place_of_supply_rule"],
            supply_classification=d["supply_classification"],
            sac_code=sac_code or (rule.configuration.sac_code if rule else ""),
            itc_eligible=d["itc_eligible"],
            rule_version=None if is_overridden else rule,
        )

        return Response(
            {
                "item_code": svc.code if svc else "",
                "service_name": svc.name if svc else "",
                "gst_category_code": result.gst_category_code,
                "gst_category_name": result.gst_category_name,
                "is_tax_inclusive": result.is_tax_inclusive,
                "inclusive_amount": str(result.inclusive_amount),
                "taxable_value": str(result.taxable_value),
                "gst_rate": str(result.gst_rate),
                "cgst_rate": str(result.cgst_rate),
                "cgst_amount": str(result.cgst_amount),
                "sgst_rate": str(result.sgst_rate),
                "sgst_amount": str(result.sgst_amount),
                "igst_rate": str(result.igst_rate),
                "igst_amount": str(result.igst_amount),
                "total_tax": str(result.total_tax),
                "line_total": str(result.line_total),
                "supply_type": result.supply_type,
                "place_of_supply_state_code": result.place_of_supply_state_code,
                "itc_eligible": result.itc_eligible,
                "itc_warning_message": result.itc_warning_message,
                "rule_version_id": result.rule_version_id,
                "gst_rule_missing": rule is None and not is_overridden,
                "requires_supply_confirmation": bool(rule and rule.configuration.requires_supply_confirmation),
                "sac_code": result.sac_code,
                "supply_classification": result.supply_classification,
            }
        )


class GSTServiceCategoryViewSet(viewsets.ModelViewSet):
    """Manage GST Service Categories (readable by staff, editable by Admin/SuperAdmin)."""

    queryset = ServiceCategory.objects.all()
    serializer_class = ServiceCategorySerializer
    permission_classes = [ReadAllStaffWriteAdminOrAbove]
    filter_backends = [DjangoFilterBackend, filters.SearchFilter, filters.OrderingFilter]
    filterset_fields = ["is_active"]
    search_fields = ["name", "code"]
    ordering_fields = ["sort_order", "name"]


class GSTCalculateBatchView(APIView):
    """Authoritative backend GST calculation for a multi-line invoice preview."""

    permission_classes = [IsStaffOrAbove]

    @extend_schema(request=GSTCalculateBatchSerializer, responses={200: OpenApiTypes.OBJECT})
    def post(self, request):
        serializer = GSTCalculateBatchSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        payload = serializer.validated_data

        profile = BusinessProfile.objects.filter(is_active=True).first()
        biz_state_code = profile.state_code if profile else "27"
        inv_date = payload.get("invoice_date") or timezone.localdate()

        line_results = []
        taxable_total = Decimal("0.00")
        cgst_total = Decimal("0.00")
        sgst_total = Decimal("0.00")
        igst_total = Decimal("0.00")
        grand_total = Decimal("0.00")

        for item in payload["items"]:
            config = None
            svc = None
            if item.get("service"):
                from apps.catalog.models import Service
                svc = Service.objects.select_related("category").filter(pk=item["service"]).first()
            svc_cat_id = item.get("service_category") or (svc.category_id if svc else None)
            sac_code = (item.get("sac_code") or "") or (svc.sac_code if svc else "")

            if item.get("configuration"):
                config = GSTConfiguration.objects.filter(pk=item["configuration"], is_active=True).first()
                if not config:
                    raise ValidationError({"configuration": "Select an active GST configuration."})
                if svc_cat_id and config.service_category_id != svc_cat_id:
                    raise ValidationError({"configuration": "GST configuration and service category must match."})
            rule = find_applicable_approved_rule(
                configuration=config,
                service_category_id=svc_cat_id,
                sac_code=sac_code,
                unit_price=item["unit_price"],
                as_of_date=inv_date,
            )
            is_overridden = bool(item.get("is_tax_overridden"))
            if is_overridden and not request.user.has_role(RoleCode.SUPER_ADMIN, RoleCode.ADMIN, RoleCode.MANAGER):
                raise ValidationError("Only a manager or administrator can preview a tax override.")
            res = calculate_line_gst(
                quantity=item["quantity"],
                unit_price=item["unit_price"],
                discount_amount=item["discount_amount"],
                gst_rate=item.get("gst_rate") if (rule is None or is_overridden) else None,
                is_tax_inclusive=item.get("is_tax_inclusive", True),
                business_state_code=biz_state_code,
                customer_state_code=payload["customer_state_code"],
                customer_gstin=payload.get("customer_gstin") or "",
                explicit_place_of_supply=payload.get("explicit_place_of_supply") or None,
                place_of_supply_rule=rule.configuration.place_of_supply_rule if rule else item["place_of_supply_rule"],
                supply_classification=item["supply_classification"],
                sac_code=sac_code or (rule.configuration.sac_code if rule else ""),
                itc_eligible=item["itc_eligible"],
                rule_version=None if is_overridden else rule,
            )
            taxable_total += res.taxable_value
            cgst_total += res.cgst_amount
            sgst_total += res.sgst_amount
            igst_total += res.igst_amount
            grand_total += res.line_total
            line_results.append(
                {
                    "item_code": svc.code if svc else "",
                    "service_name": svc.name if svc else "",
                    "gst_category_code": res.gst_category_code,
                    "gst_category_name": res.gst_category_name,
                    "is_tax_inclusive": res.is_tax_inclusive,
                    "inclusive_amount": str(res.inclusive_amount),
                    "taxable_value": str(res.taxable_value),
                    "gst_rate": str(res.gst_rate),
                    "cgst_rate": str(res.cgst_rate),
                    "cgst_amount": str(res.cgst_amount),
                    "sgst_rate": str(res.sgst_rate),
                    "sgst_amount": str(res.sgst_amount),
                    "igst_rate": str(res.igst_rate),
                    "igst_amount": str(res.igst_amount),
                    "total_tax": str(res.total_tax),
                    "line_total": str(res.line_total),
                    "supply_type": res.supply_type,
                    "place_of_supply_state_code": res.place_of_supply_state_code,
                    "itc_eligible": res.itc_eligible,
                    "itc_warning_message": res.itc_warning_message,
                    "rule_version_id": res.rule_version_id,
                    "gst_rule_missing": rule is None and not item.get("is_tax_overridden"),
                    "requires_supply_confirmation": bool(rule and rule.configuration.requires_supply_confirmation),
                    "sac_code": res.sac_code,
                }
            )

        payable_total, round_off = round_invoice_total(grand_total)
        return Response(
            {
                "lines": line_results,
                "summary": {
                    "taxable_amount": str(round_currency(taxable_total)),
                    "cgst_amount": str(round_currency(cgst_total)),
                    "sgst_amount": str(round_currency(sgst_total)),
                    "igst_amount": str(round_currency(igst_total)),
                    "total_tax": str(round_currency(cgst_total + sgst_total + igst_total)),
                    "round_off_amount": str(round_off),
                    "grand_total": str(payable_total),
                },
            }
        )
