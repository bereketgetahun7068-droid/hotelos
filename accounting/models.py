from datetime import date, timedelta
from decimal import Decimal

from django.core.exceptions import ValidationError
from django.db import models, transaction
from django.utils import timezone

from billing.models import CENT, Invoice, Payment, Refund, with_tax
from inventory.models import Movement, SupplierInvoice
from restaurant.models import Order, OrderRefund
from services.models import ServiceBooking

CHART = {
    "1000": ("Cash", "asset"), "1010": ("Bank", "asset"),
    "1100": ("Receivable", "asset"), "1200": ("Inventory", "asset"),
    "2000": ("Payable", "liability"), "2100": ("VAT payable", "liability"),
    "3000": ("Owner equity", "equity"), "4000": ("Room and guest revenue", "income"),
    "4100": ("Restaurant revenue", "income"), "4200": ("Service charge", "income"),
    "4300": ("Facility revenue", "income"), "5000": ("Cost of goods", "expense"),
    "6000": ("General expense", "expense"),
}


class Account(models.Model):
    KINDS = [(k, k.title()) for k in ["asset", "liability", "equity", "income", "expense"]]
    code = models.CharField(max_length=10, unique=True)
    name = models.CharField(max_length=60)
    kind = models.CharField(max_length=10, choices=KINDS)

    def __str__(self):
        return f"{self.code} {self.name}"


class ClosedPeriod(models.Model):
    through = models.DateField(help_text="No entries on or before this date.")


def first_open():
    last = ClosedPeriod.objects.order_by("-through").first()
    return last.through + timedelta(days=1) if last else date.min


class JournalEntry(models.Model):
    date = models.DateField(default=timezone.localdate)
    memo = models.CharField(max_length=150)
    source = models.CharField(max_length=60, unique=True, null=True, blank=True, editable=False)

    class Meta:
        verbose_name_plural = "journal entries"

    def clean(self):
        if self.date and self.date < first_open():
            raise ValidationError("That period is closed.")


class JournalLine(models.Model):
    entry = models.ForeignKey(JournalEntry, on_delete=models.PROTECT, related_name="lines")
    account = models.ForeignKey(Account, on_delete=models.PROTECT)
    debit = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    credit = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    reconciled = models.BooleanField(default=False)


def account(code):
    name, kind = CHART[code]
    return Account.objects.get_or_create(code=code, defaults={"name": name, "kind": kind})[0]


@transaction.atomic
def post(source, day, memo, *lines):
    """lines are (account or code, debit, credit)."""
    lines = [l for l in lines if l[1] or l[2]]
    if not lines or JournalEntry.objects.filter(source=source).exists():
        return
    if sum(l[1] for l in lines) != sum(l[2] for l in lines):
        raise ValidationError(f"Unbalanced entry: {memo}")
    entry = JournalEntry.objects.create(source=source, date=max(day, first_open()), memo=memo)
    for acc, debit, credit in lines:
        JournalLine.objects.create(entry=entry, debit=debit, credit=credit,
                                   account=account(acc) if isinstance(acc, str) else acc)


def till(method):
    return "1000" if method == "cash" else "1010"


@transaction.atomic
def post_all():
    """Turns business records into journal entries. Safe to run again."""
    for code in CHART:
        account(code)
    Account.objects.select_for_update().get(code="1000")
    day = timezone.localdate
    for i in Invoice.objects.all():
        post(f"invoice:{i.pk}", day(i.created_at), i.number,
             ("1100", i.total, 0), ("4000", 0, i.subtotal),
             ("4200", 0, i.service), ("2100", 0, i.vat))
    for p in Payment.objects.all():
        post(f"payment:{p.pk}", day(p.created_at), f"Payment {p.pk}",
             (till(p.method), p.amount, 0), ("1100", 0, p.amount))
    for r in Refund.objects.select_related("payment"):
        post(f"refund:{r.pk}", day(r.created_at), r.reason,
             ("1100", r.amount, 0), (till(r.payment.method), 0, r.amount))
    for o in Order.objects.filter(status="settled", method__in=["cash", "bank"]):
        t = o.amounts()
        post(f"order:{o.pk}", day(o.created_at), str(o),
             (till(o.method), o.total, 0), ("4100", 0, o.total - t["service"] - t["vat"]),
             ("4200", 0, t["service"]), ("2100", 0, t["vat"]))
    for r in OrderRefund.objects.select_related("order"):
        post(f"orderrefund:{r.pk}", day(r.created_at), r.reason,
             ("4100", r.amount, 0), (till(r.order.method), 0, r.amount))
    for b in ServiceBooking.objects.filter(status="done", method__in=["cash", "bank"]):
        if b.price:
            t = with_tax(b.price)
        else:
            t = {"subtotal": b.facility.price, "service": 0, "vat": 0,
                 "total": b.facility.price}
        post(f"service:{b.pk}", b.date, b.facility.name,
             (till(b.method), t["total"], 0), ("4300", 0, t["subtotal"]),
             ("4200", 0, t["service"]), ("2100", 0, t["vat"]))
    for s in SupplierInvoice.objects.all():
        today = day()
        post(f"supplier:{s.pk}", today, s.number, ("1200", s.amount, 0), ("2000", 0, s.amount))
        done = JournalLine.objects.filter(entry__source__startswith=f"supplierpay:{s.pk}:")
        new = s.paid - sum((l.debit for l in done), Decimal("0"))
        if new > 0:
            post(f"supplierpay:{s.pk}:{s.paid}", today, f"Paid {s.number}",
                 ("2000", new, 0), ("1010", 0, new))
    for m in Movement.objects.filter(kind__in=["sale", "issue", "count"]):
        value = (-m.quantity * m.unit_cost).quantize(CENT)
        amount = abs(value)
        debit, credit = ("5000", "1200") if value > 0 else ("1200", "5000")
        post(f"stock:{m.pk}", day(m.created_at), f"Stock {m.kind}",
             (debit, amount, 0), (credit, 0, amount))