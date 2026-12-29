from django.contrib import admin

from .models import Charge, Invoice, Payment, RatePlan, Refund


class ReadOnly(admin.ModelAdmin):
    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


admin.site.register(RatePlan)
admin.site.register([Charge, Payment, Refund, Invoice], ReadOnly)