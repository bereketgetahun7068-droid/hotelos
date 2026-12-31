
from decimal import Decimal

from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.db.models import Sum
from django.utils import timezone

from reservations.models import Reservation

POSITIVE = [MinValueValidator(Decimal("0.01"))]
CENT = Decimal("0.01")


class RatePlan(models.Model):
    name = models.CharField(max_length=50)
    discount_percent = models.DecimalField(
        max_digits=5, decimal_places=2, default=0,
        validators=[MinValueValidator(0), MaxValueValidator(100)])

    def __str__(self):
        return f"{self.name} (-{self.discount_percent}%)"


class Charge(models.Model):
    reservation = models.ForeignKey(Reservation, on_delete=models.PROTECT, related_name="charges")
    description = models.CharField(max_length=100)
    amount = models.DecimalField(max_digits=10, decimal_places=2, validators=POSITIVE)
    payer = models.CharField(max_length=100, blank=True, help_text="Empty means the guest.")
    created_at = models.DateTimeField(auto_now_add=True)


class Payment(models.Model):
    METHODS = [("cash", "Cash"), ("bank", "Bank transfer")]
    reservation = models.ForeignKey(Reservation, on_delete=models.PROTECT, related_name="payments")
    amount = models.DecimalField(max_digits=10, decimal_places=2, validators=POSITIVE)
    method = models.CharField(max_length=10, choices=METHODS)
    reference = models.CharField("bank reference", max_length=50, blank=True)
    payer = models.CharField(max_length=100, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    def clean(self):
        if self.method == "bank" and not self.reference:
            raise ValidationError("Enter the bank reference.")

    @property
    def refundable(self):
        return self.amount - (self.refunds.aggregate(t=Sum("amount"))["t"] or 0)

    def __str__(self):
        return f"{self.amount} ETB {self.get_method_display()} #{self.pk}"


class Refund(models.Model):
    payment = models.ForeignKey(Payment, on_delete=models.PROTECT, related_name="refunds")
    amount = models.DecimalField(max_digits=10, decimal_places=2, validators=POSITIVE)
    reason = models.CharField(max_length=100)
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    created_at = models.DateTimeField(auto_now_add=True)

    def clean(self):
        if self.payment_id and self.amount and self.amount > self.payment.refundable:
            raise ValidationError("Refund is more than what is left of this payment.")


def with_tax(subtotal):
    service = (subtotal * settings.SERVICE_RATE).quantize(CENT)
    vat = ((subtotal + service) * settings.VAT_RATE).quantize(CENT)
    return {"subtotal": subtotal, "service": service, "vat": vat,
            "total": subtotal + service + vat}


def nightly_rate(reservation):
    offers = [reservation.rate_plan, reservation.promo, reservation.guest.corporate]
    discount = max([Decimal(o.discount_percent) for o in offers if o], default=0)
    base = reservation.base_rate or reservation.room.room_type.price
    return (base * (100 - discount) / 100).quantize(CENT)


def room_charge(reservation):
    return (reservation.check_out - reservation.check_in).days * nightly_rate(reservation)


def totals(reservation):
    subtotal = reservation.charges.aggregate(t=Sum("amount"))["t"] or Decimal("0.00")
    paid = reservation.payments.aggregate(t=Sum("amount"))["t"] or Decimal("0.00")
    refunded = Refund.objects.filter(payment__reservation=reservation).aggregate(
        t=Sum("amount"))["t"] or Decimal("0.00")
    result = with_tax(subtotal)
    result.update(paid=paid - refunded, balance=result["total"] - paid + refunded)
    return result


def balance(reservation):
    return totals(reservation)["balance"]


class InvoiceCounter(models.Model):
    year = models.PositiveIntegerField(unique=True)
    last = models.PositiveIntegerField(default=0)


class Invoice(models.Model):
    reservation = models.OneToOneField(Reservation, on_delete=models.PROTECT)
    number = models.CharField(max_length=20, unique=True)
    subtotal = models.DecimalField(max_digits=10, decimal_places=2)
    service = models.DecimalField(max_digits=10, decimal_places=2)
    vat = models.DecimalField(max_digits=10, decimal_places=2)
    total = models.DecimalField(max_digits=10, decimal_places=2)
    created_at = models.DateTimeField(auto_now_add=True)

    @classmethod
    def issue(cls, reservation):
        """Call inside a transaction."""
        existing = cls.objects.filter(reservation=reservation).first()
        if existing:
            return existing
        year = timezone.localdate().year
        InvoiceCounter.objects.get_or_create(year=year)
        counter = InvoiceCounter.objects.select_for_update().get(year=year)
        counter.last += 1
        counter.save()
        t = totals(reservation)
        return cls.objects.create(
            reservation=reservation, number=f"INV-{year}-{counter.last:04d}",
            subtotal=t["subtotal"], service=t["service"], vat=t["vat"], total=t["total"])


def by_payer(reservation):
    rows = {}

    def row(name):
        return rows.setdefault(name.strip() or "Guest", [Decimal("0"), Decimal("0")])

    for c in reservation.charges.all():
        row(c.payer)[0] += c.amount
    for p in reservation.payments.all():
        row(p.payer)[1] += p.refundable
    return [{"name": name, "due": with_tax(sub)["total"], "paid": paid,
             "owing": with_tax(sub)["total"] - paid} for name, (sub, paid) in rows.items()]
