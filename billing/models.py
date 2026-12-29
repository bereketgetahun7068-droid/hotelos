from decimal import Decimal

from django.core.validators import MinValueValidator
from django.db import models
from django.db.models import Sum

from reservations.models import Reservation

POSITIVE = [MinValueValidator(Decimal("0.01"))]


class Charge(models.Model):
    reservation = models.ForeignKey(Reservation, on_delete=models.PROTECT, related_name="charges")
    description = models.CharField(max_length=100)
    amount = models.DecimalField(max_digits=10, decimal_places=2, validators=POSITIVE)
    created_at = models.DateTimeField(auto_now_add=True)


class Payment(models.Model):
    METHODS = [("cash", "Cash"), ("bank", "Bank transfer")]
    reservation = models.ForeignKey(Reservation, on_delete=models.PROTECT, related_name="payments")
    amount = models.DecimalField(max_digits=10, decimal_places=2, validators=POSITIVE)
    method = models.CharField(max_length=10, choices=METHODS)
    created_at = models.DateTimeField(auto_now_add=True)


def balance(reservation):
    charged = reservation.charges.aggregate(t=Sum("amount"))["t"] or 0
    paid = reservation.payments.aggregate(t=Sum("amount"))["t"] or 0
    return charged - paid