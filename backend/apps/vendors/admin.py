from django.contrib import admin

from .models import Vendor


@admin.register(Vendor)
class VendorAdmin(admin.ModelAdmin):
    list_display = ("name", "contact_person", "mobile", "category", "gstin", "is_active")
    list_filter = ("category", "is_active", "state_code")
    search_fields = ("name", "contact_person", "mobile", "gstin")
