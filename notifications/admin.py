from django.contrib import admin

from .models import ContactMessage, Subscriber, TableRequest

admin.site.register([ContactMessage, TableRequest, Subscriber])
from .models import Content

admin.site.register(Content)