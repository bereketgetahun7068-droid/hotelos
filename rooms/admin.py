from django.contrib import admin

from .models import Amenity, Branch, Hotel, Room, RoomBlock, RoomHistory, RoomType

admin.site.register([Hotel, Branch, Amenity, RoomType, RoomBlock])


@admin.register(Room)
class RoomAdmin(admin.ModelAdmin):
    list_display = ["number", "floor", "room_type", "status", "cleaning"]
    list_filter = ["status", "cleaning", "floor", "accessible"]
    filter_horizontal = ["amenities"]


@admin.register(RoomHistory)
class RoomHistoryAdmin(admin.ModelAdmin):
    list_display = ["changed_at", "room", "status", "cleaning"]
    list_filter = ["room"]

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False