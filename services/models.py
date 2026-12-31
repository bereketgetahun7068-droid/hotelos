from django.core.exceptions import ValidationError
from django.db import models
from django.db.models import Sum

from billing.models import with_tax
from reservations.models import Reservation


class Campaign(models.Model):
    name = models.CharField(max_length=80, unique=True)

    def __str__(self):
        return self.name


class Promotion(models.Model):
    code = models.CharField(max_length=20, unique=True)
    discount_percent = models.PositiveIntegerField(help_text="0 to 100")
    valid_from = models.DateField()
    valid_to = models.DateField()
    max_uses = models.PositiveIntegerField(default=100)
    min_nights = models.PositiveIntegerField(default=1)
    campaign = models.ForeignKey(Campaign, null=True, blank=True, on_delete=models.SET_NULL)

    def clean(self):
        if self.discount_percent and self.discount_percent > 100:
            raise ValidationError("Discount cannot be more than 100.")

    def check_booking(self, booking):
        if not self.valid_from <= booking.check_in <= self.valid_to:
            raise ValidationError("This promo is not valid for that arrival date.")
        if (booking.check_out - booking.check_in).days < self.min_nights:
            raise ValidationError(f"This promo needs {self.min_nights} nights or more.")
        used = Reservation.objects.filter(promo=self).exclude(pk=booking.pk).exclude(
            status__in=["cancelled", "no_show"]).count()
        if used >= self.max_uses:
            raise ValidationError("This promo has been fully used.")

    def __str__(self):
        return self.code


class Corporate(models.Model):
    name = models.CharField(max_length=80, unique=True)
    discount_percent = models.PositiveIntegerField(default=0)

    def __str__(self):
        return self.name


class Facility(models.Model):
    name = models.CharField(max_length=80, unique=True)
    capacity = models.PositiveIntegerField()
    exclusive = models.BooleanField("one booking at a time", default=False)
    price = models.DecimalField(max_digits=10, decimal_places=2)
    opens = models.TimeField()
    closes = models.TimeField()

    class Meta:
        verbose_name_plural = "facilities"

    def __str__(self):
        return f"{self.name} ({self.price})"


class ServiceBooking(models.Model):
    facility = models.ForeignKey(Facility, on_delete=models.PROTECT)
    reservation = models.ForeignKey(Reservation, null=True, blank=True, on_delete=models.PROTECT)
    customer = models.CharField(max_length=80)
    date = models.DateField()
    start = models.TimeField()
    end = models.TimeField()
    people = models.PositiveIntegerField(default=1)
    status = models.CharField(max_length=10, default="booked")
    method = models.CharField(max_length=10, blank=True)
    price = models.DecimalField(max_digits=10, decimal_places=2, null=True, editable=False)

    @property
    def total_due(self):
        return with_tax(self.facility.price)["total"]

    charge = models.OneToOneField("billing.Charge", null=True, blank=True,
                                  on_delete=models.PROTECT)

    def clean(self):
        if not (self.facility_id and self.date and self.start and self.end and self.people):
            return
        f = self.facility
        if self.end <= self.start or self.start < f.opens or self.end > f.closes:
            raise ValidationError(f"Choose a time between {f.opens} and {f.closes}.")
        others = ServiceBooking.objects.filter(
            facility=f, date=self.date, start__lt=self.end, end__gt=self.start
        ).exclude(status="cancelled").exclude(pk=self.pk)
        used = others.aggregate(t=Sum("people"))["t"] or 0
        if (f.exclusive and others.exists()) or used + self.people > f.capacity:
            raise ValidationError("The facility is full at that time.")


class LaundryPrice(models.Model):
    name = models.CharField(max_length=50, unique=True)
    price = models.DecimalField(max_digits=8, decimal_places=2)

    def __str__(self):
        return f"{self.name} ({self.price})"


class LaundryOrder(models.Model):
    reservation = models.ForeignKey(Reservation, on_delete=models.PROTECT)
    expected = models.DateField()
    status = models.CharField(max_length=10, default="received")
    charge = models.OneToOneField("billing.Charge", null=True, blank=True,
                                  on_delete=models.PROTECT)

    @property
    def total(self):
        return sum(line.quantity * line.unit_price for line in self.lines.all())


class LaundryLine(models.Model):
    order = models.ForeignKey(LaundryOrder, on_delete=models.CASCADE, related_name="lines")
    item = models.ForeignKey(LaundryPrice, on_delete=models.PROTECT)
    quantity = models.PositiveIntegerField()
    unit_price = models.DecimalField(max_digits=8, decimal_places=2)


class LaundryEvent(models.Model):
    order = models.ForeignKey(LaundryOrder, on_delete=models.CASCADE)
    status = models.CharField(max_length=10)
    created_at = models.DateTimeField(auto_now_add=True)