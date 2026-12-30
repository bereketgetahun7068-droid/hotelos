from decimal import Decimal

from django.conf import settings
from django.db import models
from django.db.models import Sum

from billing.models import CENT, with_tax


def money(queryset, field="amount"):
    return queryset.aggregate(t=Sum(field))["t"] or Decimal("0.00")


class Outlet(models.Model):
    name = models.CharField(max_length=50, unique=True)

    def __str__(self):
        return self.name


class Table(models.Model):
    outlet = models.ForeignKey(Outlet, on_delete=models.PROTECT)
    number = models.PositiveIntegerField()

    class Meta:
        constraints = [models.UniqueConstraint(fields=["outlet", "number"], name="unique_table")]

    def __str__(self):
        return f"{self.outlet} table {self.number}"


class Category(models.Model):
    name = models.CharField(max_length=50, unique=True)

    class Meta:
        verbose_name_plural = "categories"

    def __str__(self):
        return self.name


class MenuItem(models.Model):
    category = models.ForeignKey(Category, on_delete=models.PROTECT)
    name = models.CharField(max_length=80)
    price = models.DecimalField(max_digits=10, decimal_places=2)
    available = models.BooleanField(default=True)

    def __str__(self):
        return f"{self.name} ({self.price})"


class Modifier(models.Model):
    item = models.ForeignKey(MenuItem, on_delete=models.CASCADE)
    name = models.CharField(max_length=50)
    price = models.DecimalField(max_digits=10, decimal_places=2, default=0)

    def __str__(self):
        return f"{self.item.name}: {self.name} (+{self.price})"


class Shift(models.Model):
    cashier = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    opening_cash = models.DecimalField(max_digits=10, decimal_places=2)
    closing_cash = models.DecimalField(max_digits=10, decimal_places=2, null=True, blank=True)
    opened_at = models.DateTimeField(auto_now_add=True)
    closed_at = models.DateTimeField(null=True, blank=True)

    def expected(self):
        sales = money(self.order_set.filter(status="settled", method="cash"), "total")
        refunds = money(self.orderrefund_set.filter(order__method="cash"))
        return self.opening_cash + sales - refunds + money(self.cashmovement_set)


class CashMovement(models.Model):
    shift = models.ForeignKey(Shift, on_delete=models.PROTECT)
    amount = models.DecimalField(max_digits=10, decimal_places=2,
                                 help_text="Minus for cash taken out.")
    reason = models.CharField(max_length=100)
    created_at = models.DateTimeField(auto_now_add=True)


class Order(models.Model):
    KINDS = [("dine_in", "Dine-in"), ("takeaway", "Takeaway"), ("room", "Room service")]
    STATUS = [("open", "Open"), ("settled", "Settled"), ("void", "Void")]
    METHODS = [("cash", "Cash"), ("bank", "Bank transfer"), ("room", "Charge to room")]

    outlet = models.ForeignKey(Outlet, on_delete=models.PROTECT)
    kind = models.CharField(max_length=10, choices=KINDS)
    table = models.ForeignKey(Table, null=True, blank=True, on_delete=models.PROTECT)
    reservation = models.ForeignKey("reservations.Reservation", null=True, blank=True,
                                    on_delete=models.PROTECT)
    status = models.CharField(max_length=10, choices=STATUS, default="open")
    discount_percent = models.PositiveIntegerField(default=0)
    method = models.CharField(max_length=10, choices=METHODS, blank=True)
    reference = models.CharField(max_length=50, blank=True)
    total = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    shift = models.ForeignKey(Shift, null=True, blank=True, on_delete=models.PROTECT)
    charge = models.OneToOneField("billing.Charge", null=True, blank=True,
                                  on_delete=models.PROTECT)
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    created_at = models.DateTimeField(auto_now_add=True)

    def amounts(self):
        gross = sum((line.line_total for line in self.items.all()), Decimal("0.00"))
        discount = (gross * self.discount_percent / 100).quantize(CENT)
        result = with_tax(gross - discount)
        result.update(gross=gross, discount=discount)
        return result

    def refundable(self):
        return self.total - money(self.refunds.all())

    def __str__(self):
        return f"Order {self.pk}"


class OrderItem(models.Model):
    KITCHEN = [("new", "New"), ("sent", "Sent"), ("preparing", "Preparing"),
               ("ready", "Ready"), ("served", "Served")]

    order = models.ForeignKey(Order, on_delete=models.PROTECT, related_name="items")
    item = models.ForeignKey(MenuItem, on_delete=models.PROTECT)
    modifier = models.ForeignKey(Modifier, null=True, blank=True, on_delete=models.PROTECT)
    quantity = models.PositiveIntegerField(default=1)
    unit_price = models.DecimalField(max_digits=10, decimal_places=2)
    note = models.CharField(max_length=100, blank=True)
    status = models.CharField(max_length=10, choices=KITCHEN, default="new")

    @property
    def line_total(self):
        return self.unit_price * self.quantity


class OrderRefund(models.Model):
    order = models.ForeignKey(Order, on_delete=models.PROTECT, related_name="refunds")
    amount = models.DecimalField(max_digits=10, decimal_places=2)
    reason = models.CharField(max_length=100)
    shift = models.ForeignKey(Shift, null=True, blank=True, on_delete=models.PROTECT)
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    created_at = models.DateTimeField(auto_now_add=True)