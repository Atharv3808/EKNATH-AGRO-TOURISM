from django.contrib import admin

from .models import GSTConfiguration, GSTRuleVersion

admin.site.register(GSTConfiguration)
admin.site.register(GSTRuleVersion)
