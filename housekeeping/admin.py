from django.contrib import admin

from .models import LinenItem, LinenMovement, LostItem, Task


@admin.register(LinenItem)
class LinenItemAdmin(admin.ModelAdmin):
    list_display = ["name", "quantity"]


admin.site.register([Task, LostItem, LinenMovement])