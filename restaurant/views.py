from decimal import Decimal, InvalidOperation

from django.contrib import messages
from django.db import transaction
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_POST

from accounts.models import User, record
from accounts.permissions import role_required
from billing.models import Charge
from reservations.models import Reservation
from .forms import CashForm, ItemForm, MovementForm, OrderForm, SettleForm
from .models import CashMovement, Order, OrderItem, OrderRefund, Shift
from django.core.exceptions import ValidationError
from inventory.models import use_recipe
waiter = role_required("Manager", "Waiter")
chef = role_required("Manager", "Chef")


def open_shift(user):
    return Shift.objects.select_for_update().filter(cashier=user, closed_at=None).first()


@waiter
@transaction.atomic
def pos(request):
    form = OrderForm(request.POST or None)
    if form.is_valid():
        order = form.save(commit=False)
        order.created_by = request.user
        order.save()
        return redirect("order", pk=order.pk)
    orders = Order.objects.select_related("outlet", "table").order_by("-pk")
    return render(request, "pos.html", {
        "form": form, "open_orders": orders.filter(status="open"),
        "recent": orders.exclude(status="open")[:10],
        "shift": Shift.objects.filter(cashier=request.user, closed_at=None).first(),
        "cash": CashForm(), "movement": MovementForm()})


@waiter
@require_POST
@transaction.atomic
def shift_action(request):
    User.objects.select_for_update().get(pk=request.user.pk)
    shift = open_shift(request.user)
    action = request.POST.get("action")
    if action == "move" and shift:
        form = MovementForm(request.POST)
        if form.is_valid():
            CashMovement.objects.create(shift=shift, **form.cleaned_data)
            record(request, "cash movement", form.cleaned_data["amount"])
    else:
        form = CashForm(request.POST)
        if form.is_valid() and action == "open" and not shift:
            Shift.objects.create(cashier=request.user,
                                 opening_cash=form.cleaned_data["amount"])
            record(request, "opened shift", request.user)
        elif form.is_valid() and action == "close" and shift:
            shift.closing_cash = form.cleaned_data["amount"]
            shift.closed_at = timezone.now()
            shift.save()
            difference = shift.closing_cash - shift.expected()
            record(request, "closed shift", f"difference {difference}")
            messages.info(request, f"Shift closed. Difference: {difference} ETB.")
    return redirect("pos")


@waiter
@transaction.atomic
def order_detail(request, pk):
    orders = Order.objects.all()
    if request.method == "POST":
        orders = orders.select_for_update()
    order = get_object_or_404(orders, pk=pk)
    if request.method == "POST":
        error = handle(request, order, request.POST.get("action"))
        if error:
            messages.error(request, error)
        return redirect("order", pk=pk)
    return render(request, "order.html", {
        "order": order, "t": order.amounts(), "add": ItemForm(), "settle": SettleForm()})


def handle(request, order, action):
    """Returns an error message, or None."""
    manager = request.user.can_manage
    reason = request.POST.get("reason", "").strip()[:100]

    if action == "refund":
        if not manager or order.status != "settled" or order.method == "room":
            return "This order cannot be refunded here."
        try:
            amount = Decimal(request.POST.get("amount", ""))
        except InvalidOperation:
            return "Enter a valid amount."
        if not amount.is_finite() or not 0 < amount <= order.refundable() or not reason:
            return "Enter a reason and an amount within what was paid."
        shift = open_shift(request.user)
        if order.method == "cash" and not shift:
            return "Open a cashier shift first."
        OrderRefund.objects.create(order=order, amount=amount, reason=reason,
                                   shift=shift, created_by=request.user)
        record(request, "refunded order", f"{order}: {amount}")
        return None

    if order.status != "open":
        return "This order is closed."
    lines = order.items.filter(pk=request.POST.get("line") or 0)

    if action == "add":
        form = ItemForm(request.POST)
        if not form.is_valid():
            return "Check the item, extra and quantity."
        data = form.cleaned_data
        price = data["item"].price + (data["modifier"].price if data["modifier"] else 0)
        OrderItem.objects.create(order=order, unit_price=price, **data)
    elif action == "remove":
        lines.filter(status="new").delete()
    elif action == "send":
        order.items.filter(status="new").update(status="sent")
    elif action == "served":
        lines.filter(status="ready").update(status="served")
    elif action == "discount" and manager:
        value = request.POST.get("discount", "")
        if not value.isdecimal() or int(value) > 50:
            return "Discount must be 0 to 50."
        order.discount_percent = int(value)
        order.save()
        record(request, "order discount", f"{order}: {value}%")
    elif action == "void" and manager:
        if not reason:
            return "Give a reason."
        order.status = "void"
        order.save()
        record(request, "voided order", f"{order}: {reason}")
    elif action == "settle":
        return settle(request, order)
    return None


def settle(request, order):
    form = SettleForm(request.POST)
    t = order.amounts()
    if not form.is_valid() or t["total"] <= 0:
        return "Add items and choose a payment method."
    method = form.cleaned_data["method"]
    reference = form.cleaned_data["reference"]
    if method == "bank" and not reference:
        return "Enter the bank reference."
    if method == "room":
        booking = Reservation.objects.select_for_update().filter(
            pk=order.reservation_id, status="checked_in").first()
        if not booking:
            return "This order has no checked-in guest."
        order.charge = Charge.objects.create(
            reservation=booking, amount=t["total"] - t["service"] - t["vat"],
            description=f"{order.outlet} {order}")
    else:
        order.shift = open_shift(request.user)
        if not order.shift:
            return "Open a cashier shift first."
    order.method, order.reference, order.total = method, reference, t["total"]
    order.status = "settled"
    order.save()
    order.items.filter(status="new").update(status="sent")
    record(request, "settled order", f"{order}: {order.total}")
    return None


@waiter
def receipt(request, pk):
    order = get_object_or_404(Order, pk=pk, status="settled")
    return render(request, "receipt.html", {"order": order, "t": order.amounts()})


@chef
def kitchen(request):
    lines = OrderItem.objects.filter(status__in=["sent", "preparing"]).exclude(
        order__status="void").select_related("item", "modifier", "order__table").order_by("pk")
    return render(request, "kitchen.html", {"lines": lines})


@chef
@require_POST
@transaction.atomic
def kitchen_advance(request, pk):
    line = get_object_or_404(OrderItem.objects.select_for_update(), pk=pk)
    following = {"sent": "preparing", "preparing": "ready"}.get(line.status)
    if following:
        line.status = following
        line.save(update_fields=["status"])
    return redirect("kitchen")