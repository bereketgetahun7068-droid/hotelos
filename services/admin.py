from django.contrib import admin

from .models import (Campaign, Corporate, Facility, LaundryPrice, Promotion,
                     ServiceBooking)


@admin.register(Campaign)
class CampaignAdmin(admin.ModelAdmin):
    list_display = ["name", "bookings", "completed_stays"]

    def bookings(self, c):
        return sum(p.reservation_set.count() for p in c.promotion_set.all())

    def completed_stays(self, c):
        return sum(p.reservation_set.filter(status="checked_out").count()
                   for p in c.promotion_set.all())


admin.site.register([Promotion, Corporate, Facility, LaundryPrice, ServiceBooking])