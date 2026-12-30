from django.contrib import admin
from django.db import transaction

from accounts.models import record
from .models import Feedback, Guest, LoyaltyTransaction, Reservation


@admin.action(description="Merge into the oldest selected guest", permissions=["delete"])
@transaction.atomic
def merge_guests(modeladmin, request, queryset):
    keep, *others = queryset.order_by("pk")
    for other in others:
        other.reservation_set.update(guest=keep)
        other.feedback_set.update(guest=keep)
        other.loyaltytransaction_set.update(guest=keep)
        if other.user and not keep.user:
            keep.user, other.user = other.user, None
            other.save()
            keep.save()
        record(request, "merged guest", f"{other} into {keep}")
        other.delete()


@admin.register(Guest)
class GuestAdmin(admin.ModelAdmin):
    list_display = ["full_name", "phone", "vip", "points"]
    search_fields = ["full_name", "phone", "email"]
    actions = [merge_guests]


@admin.register(Reservation)
class ReservationAdmin(admin.ModelAdmin):
    list_display = ["reference", "guest", "room", "check_in", "check_out", "status", "source"]
    list_filter = ["status", "source"]
    search_fields = ["reference", "guest__full_name"]


admin.site.register([Feedback, LoyaltyTransaction])