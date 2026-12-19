from decimal import Decimal
from django.conf import settings
from django.db import models
from django.db.models import Q
from django.utils import timezone


class InvoiceType(models.TextChoices):
    TAX_INVOICE = "TAX_INVOICE", "Tax Invoice"
    CREDIT_NOTE = "CREDIT_NOTE", "Credit Note"
    DEBIT_NOTE = "DEBIT_NOTE", "Debit Note"


class InvoiceStatus(models.TextChoices):
    DRAFT = "DRAFT", "Draft"
    ISSUED = "ISSUED", "Issued"
    PARTIALLY_PAID = "PARTIALLY_PAID", "Partially Paid"
    PAID = "PAID", "Paid"
    CANCELLED = "CANCELLED", "Cancelled"


class SupplyType(models.TextChoices):
    INTRA_STATE = "INTRA_STATE", "Intra-State (CGST + SGST)"
    INTER_STATE = "INTER_STATE", "Inter-State (IGST)"


class Invoice(models.Model):
    invoice_number = models.CharField(max_length=50, unique=True, null=True, blank=True, db_index=True)
    draft_reference = models.CharField(max_length=50, unique=True, db_index=True)
    invoice_type = models.CharField(
        max_length=20,
        choices=InvoiceType.choices,
        default=InvoiceType.TAX_INVOICE,
        db_index=True,
    )
    parent_invoice = models.ForeignKey(
        "self",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="adjustment_notes",
    )
    financial_year = models.ForeignKey(
        "core.FinancialYear",
        on_delete=models.PROTECT,
        related_name="invoices",
    )
    customer = models.ForeignKey(
        "customers.Customer",
        on_delete=models.PROTECT,
        related_name="invoices",
    )
    # Nullable FK: supports multiple invoices against one booking
    booking = models.ForeignKey(
        "bookings.Booking",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="invoices",
    )
    status = models.CharField(
        max_length=20,
        choices=InvoiceStatus.choices,
        default=InvoiceStatus.DRAFT,
        db_index=True,
    )
    invoice_date = models.DateField(default=timezone.localdate, db_index=True)
    due_date = models.DateField(null=True, blank=True)

    place_of_supply_override = models.CharField(max_length=2, blank=True, default="")
    place_of_supply_state = models.CharField(max_length=100, default="Maharashtra")
    place_of_supply_state_code = models.CharField(max_length=2, default="27")
    supply_type = models.CharField(
        max_length=20,
        choices=SupplyType.choices,
        default=SupplyType.INTRA_STATE,
    )

    subtotal_amount = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal("0.00"))
    discount_amount = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal("0.00"))
    taxable_amount = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal("0.00"))
    cgst_amount = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal("0.00"))
    sgst_amount = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal("0.00"))
    igst_amount = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal("0.00"))
    round_off_amount = models.DecimalField(max_digits=6, decimal_places=2, default=Decimal("0.00"))
    grand_total = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal("0.00"))
    amount_in_words = models.CharField(max_length=500, blank=True)

    advance_received = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal("0.00"))
    paid_amount = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal("0.00"))
    balance_due = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal("0.00"))

    payment_mode_summary = models.CharField(max_length=120, blank=True)
    notes = models.TextField(blank=True)
    terms_and_conditions = models.TextField(blank=True)
    customer_snapshot = models.JSONField(null=True, blank=True)
    template_snapshot = models.JSONField(null=True, blank=True)
    cancellation_reason = models.TextField(blank=True)
    cancelled_at = models.DateTimeField(null=True, blank=True)

    issued_at = models.DateTimeField(null=True, blank=True)
    issued_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="issued_invoices",
    )
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="created_invoices",
    )
    deleted_at = models.DateTimeField(null=True, blank=True, db_index=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-invoice_date", "-id"]
        indexes = [
            models.Index(fields=["status", "invoice_date"]),
            models.Index(fields=["customer", "status"]),
            models.Index(fields=["booking"]),
            models.Index(fields=["financial_year", "status"]),
        ]
        constraints = [
            models.CheckConstraint(
                condition=Q(taxable_amount__gte=0)
                & Q(cgst_amount__gte=0)
                & Q(sgst_amount__gte=0)
                & Q(igst_amount__gte=0)
                & Q(grand_total__gte=0)
                & Q(advance_received__gte=0)
                & Q(paid_amount__gte=0),
                name="chk_invoice_monetary_nonneg",
            ),
        ]

    def __str__(self) -> str:
        return self.invoice_number or self.draft_reference


class InvoiceItem(models.Model):
    invoice = models.ForeignKey(
        Invoice,
        on_delete=models.CASCADE,
        related_name="items",
    )
    service = models.ForeignKey(
        "catalog.Service",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="invoice_items",
    )
    service_category = models.ForeignKey(
        "catalog.ServiceCategory",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="invoice_items",
    )
    booking_item = models.ForeignKey(
        "bookings.BookingItem",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="invoice_items",
    )
    gst_rule_version = models.ForeignKey(
        "gst.GSTRuleVersion",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="invoice_items",
    )
    tax_adjustment_for = models.ForeignKey(
        "self", on_delete=models.PROTECT, null=True, blank=True, related_name="tax_adjustments",
    )
    tax_adjustment_base = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal("0.00"))
    description = models.CharField(max_length=255)
    item_code = models.CharField(max_length=50, blank=True)
    sac_code = models.CharField(max_length=10, blank=True)
    quantity = models.DecimalField(max_digits=10, decimal_places=2, default=Decimal("1.00"))
    unit_price = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal("0.00"))
    original_unit_price = models.DecimalField(max_digits=12, decimal_places=2, null=True, blank=True)
    is_price_overridden = models.BooleanField(default=False)
    discount_amount = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal("0.00"))
    is_tax_inclusive = models.BooleanField(default=True)

    taxable_value = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal("0.00"))
    gst_rate = models.DecimalField(max_digits=5, decimal_places=2, default=Decimal("0.00"))
    cgst_rate = models.DecimalField(max_digits=5, decimal_places=2, default=Decimal("0.00"))
    cgst_amount = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal("0.00"))
    sgst_rate = models.DecimalField(max_digits=5, decimal_places=2, default=Decimal("0.00"))
    sgst_amount = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal("0.00"))
    igst_rate = models.DecimalField(max_digits=5, decimal_places=2, default=Decimal("0.00"))
    igst_amount = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal("0.00"))
    line_total = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal("0.00"))
    itc_eligible = models.BooleanField(default=False)
    is_tax_overridden = models.BooleanField(default=False)
    tax_override_reason = models.CharField(max_length=255, blank=True)
    supply_confirmation_reason = models.CharField(max_length=255, blank=True)

    class Meta:
        ordering = ["id"]
        constraints = [
            models.CheckConstraint(
                condition=Q(quantity__gt=0)
                & Q(unit_price__gte=0)
                & Q(discount_amount__gte=0)
                & Q(taxable_value__gte=0)
                & Q(line_total__gte=0),
                name="chk_invoice_item_amounts_valid",
            ),
        ]

    def __str__(self) -> str:
        return f"{self.description} (₹{self.line_total})"


class InvoiceTaxSnapshot(models.Model):
    invoice = models.OneToOneField(
        Invoice,
        on_delete=models.CASCADE,
        related_name="tax_snapshot",
    )
    business_gstin = models.CharField(max_length=15)
    business_state_code = models.CharField(max_length=2)
    customer_gstin = models.CharField(max_length=15, blank=True)
    place_of_supply_state_code = models.CharField(max_length=2)
    supply_type = models.CharField(max_length=20)
    rules_snapshot = models.JSONField(default=list)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self) -> str:
        return f"TaxSnapshot for {self.invoice}"


class InvoiceTemplateConfig(models.Model):
    """Persistent, admin-editable invoice template configuration."""

    # Business Branding
    logo = models.ImageField(upload_to="invoice_assets/", null=True, blank=True)
    signature_image = models.ImageField(upload_to="invoice_assets/", null=True, blank=True)
    business_name_mr = models.CharField(
        max_length=200, default="एकनाथ ॲग्रो टुरिजम, लोणंद"
    )
    business_name_en = models.CharField(
        max_length=200, default="EKNATH AGRO TOURISM, LONAND"
    )
    legal_entity_name = models.CharField(
        max_length=200, default="SHELKE UDAYOG SAMUHA LONAND"
    )
    gstin = models.CharField(max_length=20, default="27ADGFS3125H1Z4")
    pan_number = models.CharField(max_length=20, blank=True, default="ADGFS3125H")
    address = models.TextField(
        default="लोणंद, (खंडाळा नाका) ता. खंडाळा, जि. सातारा – 415521."
    )
    mobile = models.CharField(max_length=30, default="8689800199")
    email = models.EmailField(blank=True, default="")
    bank_name = models.CharField(
        max_length=150, blank=True, default="State Bank of India, Lonand"
    )
    bank_account_name = models.CharField(
        max_length=150, blank=True, default="Shelke Udyog Samuh, Lonand"
    )
    bank_account_number = models.CharField(max_length=50, blank=True, default="")
    bank_ifsc = models.CharField(max_length=20, blank=True, default="")
    footer_text = models.TextField(
        default="एकनाथ ॲग्रो टुरिजम, लोणंद\nGST नोंदणीकृत संस्था\nशेळके उद्योग समूह, लोणंद"
    )
    authorized_signatory_label = models.CharField(
        max_length=120, default="अधिकृत स्वाक्षरी / Authorised Signatory"
    )
    terms_and_conditions = models.TextField(blank=True, default="")

    # Appearance
    header_layout = models.CharField(max_length=30, default="classic_split")
    logo_size = models.CharField(max_length=10, default="md")
    logo_alignment = models.CharField(max_length=10, default="left")
    business_name_alignment = models.CharField(max_length=10, default="center")
    invoice_title = models.CharField(
        max_length=120, default="TAX INVOICE / कर बीजक"
    )
    primary_color = models.CharField(max_length=20, default="#7F1D1D")
    table_header_style = models.CharField(max_length=20, default="solid")
    font_size = models.CharField(max_length=10, default="md")
    page_margin = models.CharField(max_length=15, default="normal")
    border_style = models.CharField(max_length=15, default="classic")
    signature_position = models.CharField(max_length=10, default="right")

    # Field Visibility
    show_logo = models.BooleanField(default=True)
    show_marathi_name = models.BooleanField(default=True)
    show_customer_gstin = models.BooleanField(default=True)
    show_customer_address = models.BooleanField(default=True)
    show_bank_details = models.BooleanField(default=True)
    show_payment_details = models.BooleanField(default=True)
    show_payment_summary = models.BooleanField(default=True)
    show_amount_in_words = models.BooleanField(default=True)
    show_authorized_signature = models.BooleanField(default=True)
    show_terms_and_conditions = models.BooleanField(default=False)
    show_sac_code = models.BooleanField(default=True)
    use_bilingual_table_headers = models.BooleanField(default=True)

    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "Invoice template configuration"

    @classmethod
    def get_active(cls) -> "InvoiceTemplateConfig":
        obj = cls.objects.order_by("id").first()
        if obj is None:
            obj = cls.objects.create()
        return obj

    def to_snapshot(self, request=None) -> dict:
        def _url(field):
            if not field:
                return None
            url = field.url
            if request is not None:
                return request.build_absolute_uri(url)
            return url

        return {
            "logo_url": _url(self.logo),
            "logo_path": self.logo.path if self.logo else None,
            "signature_image_url": _url(self.signature_image),
            "signature_image_path": self.signature_image.path if self.signature_image else None,
            "business_name_mr": self.business_name_mr,
            "business_name_en": self.business_name_en,
            "legal_entity_name": self.legal_entity_name,
            "gstin": self.gstin,
            "pan_number": self.pan_number,
            "address": self.address,
            "mobile": self.mobile,
            "email": self.email,
            "bank_name": self.bank_name,
            "bank_account_name": self.bank_account_name,
            "bank_account_number": self.bank_account_number,
            "bank_ifsc": self.bank_ifsc,
            "footer_text": self.footer_text,
            "authorized_signatory_label": self.authorized_signatory_label,
            "terms_and_conditions": self.terms_and_conditions,
            "header_layout": self.header_layout,
            "logo_size": self.logo_size,
            "logo_alignment": self.logo_alignment,
            "business_name_alignment": self.business_name_alignment,
            "invoice_title": self.invoice_title,
            "primary_color": self.primary_color,
            "table_header_style": self.table_header_style,
            "font_size": self.font_size,
            "page_margin": self.page_margin,
            "border_style": self.border_style,
            "signature_position": self.signature_position,
            "show_logo": self.show_logo,
            "show_marathi_name": self.show_marathi_name,
            "show_customer_gstin": self.show_customer_gstin,
            "show_customer_address": self.show_customer_address,
            "show_bank_details": self.show_bank_details,
            "show_payment_details": self.show_payment_details,
            "show_payment_summary": self.show_payment_summary,
            "show_amount_in_words": self.show_amount_in_words,
            "show_authorized_signature": self.show_authorized_signature,
            "show_terms_and_conditions": self.show_terms_and_conditions,
            "show_sac_code": self.show_sac_code,
            "use_bilingual_table_headers": self.use_bilingual_table_headers,
        }

    def __str__(self) -> str:
        return f"InvoiceTemplateConfig ({self.business_name_en})"


class PriceAuditLog(models.Model):
    """Audit trail for manual service price overrides on invoices."""

    invoice = models.ForeignKey(
        Invoice,
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name="price_audit_logs",
    )
    invoice_item = models.ForeignKey(
        InvoiceItem,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="price_audit_logs",
    )
    service = models.ForeignKey(
        "catalog.Service",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="price_audit_logs",
    )
    item_code = models.CharField(max_length=50, blank=True)
    default_price = models.DecimalField(max_digits=12, decimal_places=2)
    overridden_price = models.DecimalField(max_digits=12, decimal_places=2)
    reason = models.CharField(max_length=255, blank=True)
    changed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="price_audit_logs",
    )
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self) -> str:
        return f"{self.item_code or 'ITEM'}: {self.default_price} -> {self.overridden_price}"
