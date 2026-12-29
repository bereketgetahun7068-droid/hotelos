from django.contrib import admin
from .models import Hotel, RoomType, Room

admin.site.register([Hotel, RoomType, Room])