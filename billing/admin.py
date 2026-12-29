from django.contrib import admin
from .models import Charge, Payment

admin.site.register([Charge, Payment])