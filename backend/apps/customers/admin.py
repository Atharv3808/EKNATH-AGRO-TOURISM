from django.contrib import admin

from .models import Customer


@admin.register(Customer)
class CustomerAdmin(admin.ModelAdmin):
    list_display = ("name", "mobile", "customer_type", "gstin", "state_code", "is_active")
    list_filter = ("customer_type", "is_active", "state_code")
    search_fields = ("name", "mobile", "email", "gstin")
