from django.contrib import admin

from .models import Booking, BookingHistory, BookingItem, BookingLedgerEntry, ResourceBlock


class BookingItemInline(admin.TabularInline):
    model = BookingItem
    extra = 0


@admin.register(Booking)
class BookingAdmin(admin.ModelAdmin):
    list_display = (
        "booking_reference",
        "customer",
        "booking_kind",
        "status",
        "start_datetime",
        "end_datetime",
        "agreed_value",
    )
    list_filter = ("status", "booking_kind", "booking_scope")
    search_fields = ("booking_reference", "customer__name", "customer__mobile")
    inlines = [BookingItemInline]


admin.site.register(BookingLedgerEntry)
admin.site.register(BookingHistory)
admin.site.register(ResourceBlock)
