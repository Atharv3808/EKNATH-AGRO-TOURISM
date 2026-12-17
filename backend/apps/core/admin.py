from django.contrib import admin

from .models import AuditLog, BusinessProfile, BusinessSettings, FinancialYear

admin.site.register(BusinessProfile)
admin.site.register(BusinessSettings)
admin.site.register(FinancialYear)


@admin.register(AuditLog)
class AuditLogAdmin(admin.ModelAdmin):
    list_display = ("created_at", "user", "action", "model_name", "object_id")
    list_filter = ("action", "model_name")
    readonly_fields = (
        "user",
        "action",
        "model_name",
        "object_id",
        "object_repr",
        "changes",
        "ip_address",
        "created_at",
    )
