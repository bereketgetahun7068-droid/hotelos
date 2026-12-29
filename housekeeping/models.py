from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models
from django.db.models import Sum

from rooms.models import Room


class Task(models.Model):
    KINDS = [("departure", "Departure"), ("stayover", "Stayover")]
    STATUS = [("pending", "Pending"), ("assigned", "Assigned"),
              ("in_progress", "In progress"), ("completed", "Completed"),
              ("inspected", "Inspected")]

    room = models.ForeignKey(Room, on_delete=models.CASCADE)
    kind = models.CharField(max_length=10, choices=KINDS)
    status = models.CharField(max_length=15, choices=STATUS, default="pending")
    assigned_to = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True,
                                    on_delete=models.SET_NULL)
    defects = models.CharField(max_length=200, blank=True)
    inspection_note = models.CharField(max_length=200, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    @classmethod
    def open_for(cls, room, kind):
        task = cls.objects.filter(room=room).exclude(status="inspected").first()
        return task or cls.objects.create(room=room, kind=kind)


class LostItem(models.Model):
    room = models.ForeignKey(Room, on_delete=models.PROTECT)
    description = models.CharField(max_length=200)
    found_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    found_at = models.DateTimeField(auto_now_add=True)
    returned = models.BooleanField(default=False)


class LinenItem(models.Model):
    name = models.CharField(max_length=50, unique=True)

    @property
    def quantity(self):
        return self.linenmovement_set.aggregate(t=Sum("change"))["t"] or 0

    def __str__(self):
        return self.name


class LinenMovement(models.Model):
    item = models.ForeignKey(LinenItem, on_delete=models.PROTECT)
    change = models.IntegerField(help_text="Positive = received, negative = used or lost.")
    reason = models.CharField(max_length=100)
    created_at = models.DateTimeField(auto_now_add=True)

    def clean(self):
        if self.item_id and self.change is not None and self.item.quantity + self.change < 0:
            raise ValidationError("Not enough stock.")