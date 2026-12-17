from django.contrib import admin

from .models import Resource, Service, ServiceCategory

admin.site.register(ServiceCategory)


@admin.register(Service)
class ServiceAdmin(admin.ModelAdmin):
    list_display = ("name", "code", "category", "unit", "base_price", "sac_code", "is_active")
    list_filter = ("category", "unit", "is_active")
    search_fields = ("name", "code", "sac_code")


@admin.register(Resource)
class ResourceAdmin(admin.ModelAdmin):
    list_display = ("name", "code", "resource_type", "capacity", "base_rate", "occupancy_status", "is_active")
    list_filter = ("resource_type", "occupancy_status", "is_active")
    search_fields = ("name", "code")
