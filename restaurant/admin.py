from django.contrib import admin

from .models import Category, MenuItem, Modifier, Order, Outlet, Shift, Table


class ReadOnly(admin.ModelAdmin):
    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


admin.site.register([Outlet, Table, Category, MenuItem, Modifier])
admin.site.register([Order, Shift], ReadOnly)