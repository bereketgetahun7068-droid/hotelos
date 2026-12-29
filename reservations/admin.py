from django.contrib import admin
from .models import Guest, Reservation

admin.site.register([Guest, Reservation])