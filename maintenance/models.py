from django.conf import settings
from django.db import models


class Asset(models.Model):
    name = models.CharField(max_length=80)
    room = models.ForeignKey("rooms.Room", null=True, blank=True, on_delete=models.SET_NULL)
    bought_on = models.DateField(null=True, blank=True)

    def __str__(self):
        return self.name


class Job(models.Model):
    PRIORITY = [("low", "Low"), ("normal", "Normal"), ("urgent", "Urgent")]

    room = models.ForeignKey("rooms.Room", null=True, blank=True, on_delete=models.PROTECT)
    asset = models.ForeignKey(Asset, null=True, blank=True, on_delete=models.PROTECT)
    description = models.CharField(max_length=200)
    priority = models.CharField(max_length=10, choices=PRIORITY, default="normal")
    unsafe = models.BooleanField("room cannot be used", default=False)
    photo_link = models.URLField(blank=True)
    status = models.CharField(max_length=15, default="open")
    assigned_to = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True,
                                    on_delete=models.SET_NULL)
    parts_cost = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    labor_cost = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    created_at = models.DateTimeField(auto_now_add=True)


class Schedule(models.Model):
    asset = models.ForeignKey(Asset, on_delete=models.CASCADE)
    task = models.CharField(max_length=100)
    every_days = models.PositiveIntegerField()
    next_due = models.DateField()