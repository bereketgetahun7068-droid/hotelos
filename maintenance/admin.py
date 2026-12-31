from django.contrib import admin

from .models import Asset, Job, Schedule

admin.site.register([Asset, Job, Schedule])