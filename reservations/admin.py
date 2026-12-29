from django.contrib import admin

from .models import Guest, Reservation

admin.site.register(Guest)


@admin.register(Reservation)
class ReservationAdmin(admin.ModelAdmin):
    list_display = ["reference", "guest", "room", "check_in", "check_out", "status", "source"]
    list_filter = ["status", "source"]
    search_fields = ["reference", "guest__full_name"]