from decimal import Decimal

from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.validators import MinValueValidator
from django.db import models, transaction
from django.db.models import Sum

QTY = {"max_digits": 12, "decimal_places": 3}
MONEY = {"max_digits": 12, "decimal_places": 2}
POSITIVE = [MinValueValidator(Decimal("0.001"))]


class StockCategory(models.Model):
    name = models.CharField(max_length=50, unique=True)

    class Meta:
        verbose_name_plural = "stock categories"

    def __str__(self):
        return self.name


class Item(models.Model):
    name = models.CharField(max_length=80, unique=True)
    category = models.ForeignKey(StockCategory, on_delete=models.PROTECT)
    unit = models.CharField(max_length=20, help_text="kg, litre, piece")
    reorder_level = models.DecimalField(default=0, **QTY)
    average_cost = models.DecimalField(default=0, editable=False, **MONEY)

    @property
    def quantity(self):
        return self.movement_set.aggregate(t=Sum("quantity"))["t"] or Decimal("0")

    def at(self, location):
        return (self.movement_set.filter(location=location)
                .aggregate(t=Sum("quantity"))["t"] or Decimal("0"))

    def __str__(self):
        return f"{self.name} ({self.unit})"


class Location(models.Model):
    name = models.CharField(max_length=50, unique=True)

    def __str__(self):
        return self.name


class Movement(models.Model):
    item = models.ForeignKey(Item, on_delete=models.PROTECT)
    location = models.ForeignKey(Location, on_delete=models.PROTECT)
    quantity = models.DecimalField(**QTY)
    kind = models.CharField(max_length=10)
    unit_cost = models.DecimalField(**MONEY)
    batch = models.CharField(max_length=30, blank=True)
    expiry = models.DateField(null=True, blank=True)
    reason = models.CharField(max_length=100, blank=True)
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    created_at = models.DateTimeField(auto_now_add=True)


@transaction.atomic
def move(item, location, quantity, kind, user, **extra):
    """The only way stock changes."""
    item = Item.objects.select_for_update().get(pk=item.pk)
    if item.at(location) + quantity < 0:
        raise ValidationError(f"Not enough {item.name} in {location}.")
    extra.setdefault("unit_cost", item.average_cost)
    Movement.objects.create(item=item, location=location, quantity=quantity,
                            kind=kind, user=user, **extra)


@transaction.atomic
def receive(item, location, quantity, price, user, **extra):
    """Costing method: weighted average."""
    item = Item.objects.select_for_update().get(pk=item.pk)
    old = item.quantity
    item.average_cost = ((old * item.average_cost + quantity * price)
                         / (old + quantity)).quantize(Decimal("0.01"))
    item.save(update_fields=["average_cost"])
    move(item, location, quantity, "receive", user, unit_cost=price, **extra)


class RecipeLine(models.Model):
    menu_item = models.ForeignKey("restaurant.MenuItem", on_delete=models.CASCADE)
    item = models.ForeignKey(Item, on_delete=models.PROTECT)
    quantity = models.DecimalField(validators=POSITIVE, help_text="Per one dish.", **QTY)


def use_recipe(line, user):
    parts = RecipeLine.objects.filter(menu_item=line.item)
    if not parts:
        return
    kitchen = Location.objects.filter(name="Kitchen").first()
    if not kitchen:
        raise ValidationError("Create a stock location named Kitchen.")
    for part in parts:
        move(part.item, kitchen, -part.quantity * line.quantity, "sale", user,
             reason=str(line.order))


class Supplier(models.Model):
    name = models.CharField(max_length=80, unique=True)
    phone = models.CharField(max_length=20)
    payment_terms = models.CharField(max_length=100, blank=True)

    def __str__(self):
        return self.name


class PurchaseRequest(models.Model):
    item = models.ForeignKey(Item, on_delete=models.PROTECT)
    quantity = models.DecimalField(validators=POSITIVE, **QTY)
    reason = models.CharField(max_length=100)
    code = models.CharField(max_length=12, blank=True)
    status = models.CharField(max_length=10, default="pending")
    requested_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    created_at = models.DateTimeField(auto_now_add=True)


class Quotation(models.Model):
    request = models.ForeignKey(PurchaseRequest, on_delete=models.CASCADE, related_name="quotes")
    supplier = models.ForeignKey(Supplier, on_delete=models.PROTECT)
    unit_price = models.DecimalField(validators=POSITIVE, **MONEY)
    delivery_days = models.PositiveIntegerField(default=3)

    class Meta:
        ordering = ["unit_price"]


class PurchaseOrder(models.Model):
    request = models.OneToOneField(PurchaseRequest, on_delete=models.PROTECT)
    supplier = models.ForeignKey(Supplier, on_delete=models.PROTECT)
    unit_price = models.DecimalField(**MONEY)
    expected = models.DateField()
    received = models.DecimalField(default=0, **QTY)
    received_on = models.DateField(null=True, blank=True)
    condition = models.CharField(max_length=100, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    @property
    def remaining(self):
        return self.request.quantity - self.received

    @property
    def received_value(self):
        return (self.received * self.unit_price).quantize(Decimal("0.01"))


class SupplierInvoice(models.Model):
    order = models.OneToOneField(PurchaseOrder, on_delete=models.PROTECT, related_name="invoice")
    number = models.CharField(max_length=40)
    amount = models.DecimalField(validators=POSITIVE, **MONEY)
    paid = models.DecimalField(default=0, **MONEY)

    @property
    def outstanding(self):
        return self.amount - self.paid