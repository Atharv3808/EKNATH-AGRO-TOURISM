from django.contrib import admin

from .models import Expense, ExpenseAttachment, VendorPayment

admin.site.register(Expense)
admin.site.register(ExpenseAttachment)
admin.site.register(VendorPayment)
