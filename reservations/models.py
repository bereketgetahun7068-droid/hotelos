import uuid
from datetime import timedelta

from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models
from django.db.models import Sum

from rooms.models import Room


class Guest(models.Model):
    CONTACT = [("phone", "Phone"), ("email", "Email"), ("none", "Do not contact")]

    full_name = models.CharField(max_length=100)
    phone = models.CharField(max_length=20)
    email = models.EmailField(blank=True)
    vip = models.BooleanField("VIP", default=False)
    preferences = models.TextField(blank=True)
    contact_preference = models.CharField(max_length=10, choices=CONTACT, default="phone")
    marketing_consent = models.BooleanField(default=False)
    corporate = models.ForeignKey("services.Corporate", null=True, blank=True,
                                  on_delete=models.SET_NULL)
    user = models.OneToOneField(settings.AUTH_USER_MODEL, null=True, blank=True,
                                on_delete=models.SET_NULL, related_name="guest_profile")

    def clean(self):
        if self.pk is None and Guest.objects.filter(phone=self.phone).exists():
            raise ValidationError("A guest with this phone number already exists.")

    @property
    def points(self):
        return self.loyaltytransaction_set.aggregate(t=Sum("points"))["t"] or 0

    def __str__(self):
        return self.full_name


class Feedback(models.Model):
    KINDS = [("complaint", "Complaint"), ("request", "Service request"), ("review", "Feedback")]

    guest = models.ForeignKey(Guest, on_delete=models.PROTECT)
    kind = models.CharField(max_length=10, choices=KINDS)
    message = models.TextField()
    resolved = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)


class LoyaltyTransaction(models.Model):
    guest = models.ForeignKey(Guest, on_delete=models.PROTECT)
    points = models.IntegerField(help_text="Use a minus number when points are spent.")
    reason = models.CharField(max_length=100)
    created_at = models.DateTimeField(auto_now_add=True)


class Reservation(models.Model):
    STATUS = [
        ("confirmed", "Confirmed"),
        ("checked_in", "Checked in"),
        ("checked_out", "Checked out"),
        ("cancelled", "Cancelled"),
        ("no_show", "No-show"),
    ]
    SOURCES = [("walk_in", "Walk-in"), ("phone", "Phone"), ("website", "Website")]
    ACTIVE = ["confirmed", "checked_in"]

    reference = models.CharField(max_length=12, unique=True, null=True, editable=False)
    group_code = models.CharField(max_length=12, blank=True)
    base_rate = models.DecimalField(max_digits=10, decimal_places=2, null=True, editable=False)
    guest = models.ForeignKey(Guest, on_delete=models.PROTECT)
    room = models.ForeignKey(Room, on_delete=models.PROTECT)
    check_in = models.DateField()
    check_out = models.DateField()
    status = models.CharField(max_length=20, choices=STATUS, default="confirmed")
    source = models.CharField(max_length=10, choices=SOURCES, default="walk_in")
    special_requests = models.TextField(blank=True)
    cancel_requested = models.BooleanField(default=False)
    cancel_requested_on = models.DateField(null=True, blank=True, editable=False)
    id_verified = models.BooleanField("ID verified", default=False)
    key_card = models.CharField(max_length=20, blank=True)
    late_checkout = models.TimeField(null=True, blank=True)
    rate_plan = models.ForeignKey("billing.RatePlan", null=True, blank=True,
                                  on_delete=models.PROTECT)
    promo = models.ForeignKey("services.Promotion", null=True, blank=True,
                              on_delete=models.PROTECT)
    checked_in_at = models.DateTimeField(null=True, blank=True, editable=False)
    checked_out_at = models.DateTimeField(null=True, blank=True, editable=False)

    @property
    def free_cancel_until(self):
        return self.check_in - timedelta(days=settings.FREE_CANCEL_DAYS)

    def save(self, *args, **kwargs):
        if not self.reference:
            self.reference = "HT-" + uuid.uuid4().hex[:8].upper()
        if self.base_rate is None:
            self.base_rate = self.room.room_type.price
        super().save(*args, **kwargs)

    def clean(self):
        if not (self.room_id and self.check_in and self.check_out):
            return
        if self.check_out <= self.check_in:
            raise ValidationError("Check-out must be after check-in.")
        if self.promo and self.status == "confirmed":
            self.promo.check_booking(self)
        if self.status not in self.ACTIVE:
            return
        if self.status == "confirmed" and self.room.status == "maintenance":
            raise ValidationError("This room is under maintenance.")
        if self.room.roomblock_set.filter(
                start__lt=self.check_out, end__gt=self.check_in).exists():
            raise ValidationError("This room is blocked for those dates.")
        clash = Reservation.objects.filter(
            room_id=self.room_id,
            status__in=self.ACTIVE,
            check_in__lt=self.check_out,
            check_out__gt=self.check_in,
        ).exclude(pk=self.pk)
        if clash.exists():
            raise ValidationError("This room is already booked for those dates.")

    def __str__(self):
        return f"{self.guest} - {self.room}"