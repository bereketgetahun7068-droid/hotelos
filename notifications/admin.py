from django.contrib import admin

from .models import ContactMessage, Subscriber, TableRequest

admin.site.register([ContactMessage, TableRequest, Subscriber])