from django.contrib import admin
from django.db.models import F

from .models import (Item, Location, Movement, PurchaseOrder, RecipeLine,
                     StockCategory, Supplier)


@admin.register(Item)
class ItemAdmin(admin.ModelAdmin):
    list_display = ["name", "quantity", "unit", "reorder_level", "average_cost"]


@admin.register(Supplier)
class SupplierAdmin(admin.ModelAdmin):
    list_display = ["name", "phone", "payment_terms", "orders", "on_time"]

    def orders(self, supplier):
        return PurchaseOrder.objects.filter(supplier=supplier).count()

    def on_time(self, supplier):
        return PurchaseOrder.objects.filter(
            supplier=supplier, received_on__lte=F("expected")).count()


@admin.register(Movement)
class MovementAdmin(admin.ModelAdmin):
    list_display = ["created_at", "item", "location", "quantity", "kind", "user"]

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


admin.site.register([StockCategory, Location, RecipeLine])