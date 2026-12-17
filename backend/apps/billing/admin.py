from django.contrib import admin

from .models import Invoice, InvoiceItem, InvoiceTaxSnapshot


class InvoiceItemInline(admin.TabularInline):
    model = InvoiceItem
    extra = 0


@admin.register(Invoice)
class InvoiceAdmin(admin.ModelAdmin):
    list_display = ("invoice_number", "draft_reference", "customer", "status", "grand_total", "balance_due")
    list_filter = ("status", "invoice_type", "supply_type")
    search_fields = ("invoice_number", "draft_reference", "customer__name")
    inlines = [InvoiceItemInline]


admin.site.register(InvoiceTaxSnapshot)
