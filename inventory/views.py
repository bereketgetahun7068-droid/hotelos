
import uuid
from datetime import timedelta
from decimal import Decimal, InvalidOperation

from django.contrib import messages
from django.core.exceptions import PermissionDenied, ValidationError
from django.db import transaction
from django.db.models import F
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone

from accounts.models import record
from accounts.permissions import role_required
from .forms import InvoiceForm, MoveForm, QuoteForm, ReceiveForm, RequestLines
from .models import (Item, Movement, PurchaseOrder, PurchaseRequest, Quotation,
                     SupplierInvoice, move, receive)


def need(user, *roles):
    if not user.has_role(*roles):
        raise PermissionDenied


def expiring_batches(items):
    """Estimate, assuming the earliest expiry is used first."""
    limit, found = timezone.localdate() + timedelta(days=30), []
    for item in items:
        left = item.stock
        for m in item.movement_set.filter(kind="receive").order_by(
                F("expiry").desc(nulls_first=True), "-created_at"):
            m.left = max(min(left, m.quantity), 0)
            left -= m.left
            if m.left and m.expiry and m.expiry <= limit:
                found.append(m)
    return sorted(found, key=lambda m: m.expiry)


@role_required("Manager", "Storekeeper")
@transaction.atomic
def stock(request):
    form = MoveForm(request.POST or None)
    if form.is_valid():
        d = form.cleaned_data
        item = Item.objects.select_for_update().get(pk=d["item"].pk)
        place, target, qty = d["location"], d["to_location"], d["quantity"]
        try:
            if d["action"] == "count":
                need(request.user, "Manager")
                move(item, place, qty - item.at(place), "count", request.user,
                     reason=d["reason"])
            elif qty <= 0:
                raise ValidationError("Quantity must be more than zero.")
            elif d["action"] == "issue":
                move(item, place, -qty, "issue", request.user, reason=d["reason"])
            else:
                if not target or target == place:
                    raise ValidationError("Choose a different destination.")
                move(item, place, -qty, "transfer", request.user, reason=d["reason"])
                move(item, target, qty, "transfer", request.user, reason=d["reason"])
        except ValidationError as error:
            messages.error(request, " ".join(error.messages))
        else:
            record(request, f"stock {d['action']}", f"{qty} {item}")
            messages.success(request, "Saved.")
        return redirect("stock")
    items = list(Item.objects.order_by("name"))
    for i in items:
        i.stock = i.quantity
        i.value = (i.stock * i.average_cost).quantize(Decimal("0.01"))
    return render(request, "stock.html", {
        "items": items, "form": form, "total": sum(i.value for i in items),
        "expiring": expiring_batches(items)})


@role_required("Manager", "Storekeeper", "Procurement", "Chef")
@transaction.atomic
def purchasing(request):
    if request.method == "POST":
        error = handle(request, request.POST.get("action"))
        if error:
            messages.error(request, error)
        return redirect("purchasing")
    return render(request, "purchasing.html", {
        "new": RequestLines(), "quote": QuoteForm(), "receive": ReceiveForm(),
        "invoice": InvoiceForm(),
        "requests": PurchaseRequest.objects.filter(status__in=["pending", "approved"])
        .select_related("item"),
        "orders": PurchaseOrder.objects.select_related(
            "request__item", "supplier").order_by("-pk")})


def handle(request, action):
    user, data = request.user, request.POST
    pk = data.get("pk") or 0

    if action == "request":
        lines = RequestLines(data)
        reason = data.get("reason", "").strip()[:100]
        if not lines.is_valid() or not reason:
            return "Check the items and give a reason."
        chosen = [f.cleaned_data for f in lines if f.cleaned_data]
        if not chosen:
            return "Add at least one item."
        code = "PR-" + uuid.uuid4().hex[:6].upper()
        for row in chosen:
            PurchaseRequest.objects.create(
                reason=reason, code=code, requested_by=user, **row)
        record(request, "purchase request", code)

    elif action in ["approve", "reject", "quote"]:
        req = get_object_or_404(PurchaseRequest.objects.select_for_update(), pk=pk)
        if action == "quote":
            need(user, "Manager", "Procurement")
            form = QuoteForm(data)
            if req.status != "approved" or not form.is_valid():
                return "Check the quotation."
            quote = form.save(commit=False)
            quote.request = req
            quote.save()
        else:
            need(user, "Manager")
            if req.status != "pending":
                return "Already decided."
            req.status = "approved" if action == "approve" else "rejected"
            req.save()
            record(request, f"{action} request", req.item)

    elif action == "order":
        need(user, "Manager", "Procurement")
        quote = get_object_or_404(Quotation, pk=pk)
        req = PurchaseRequest.objects.select_for_update().get(pk=quote.request_id)
        if req.status != "approved":
            return "This request cannot be ordered."
        PurchaseOrder.objects.create(
            request=req, supplier=quote.supplier, unit_price=quote.unit_price,
            expected=timezone.localdate() + timedelta(days=quote.delivery_days))
        req.status = "ordered"
        req.save()
        record(request, "purchase order", req.item)

    elif action == "receive":
        need(user, "Manager", "Storekeeper")
        order = get_object_or_404(PurchaseOrder.objects.select_for_update(), pk=pk)
        form = ReceiveForm(data)
        if not form.is_valid() or form.cleaned_data["quantity"] > order.remaining:
            return "Enter a quantity no larger than what remains."
        d = form.cleaned_data
        receive(order.request.item, d["location"], d["quantity"], order.unit_price,
                user, batch=d["batch"], expiry=d["expiry"], reason=f"PO {order.pk}")
        order.received += d["quantity"]
        order.received_on = timezone.localdate()
        order.condition = d["condition"]
        order.save()
        record(request, "received goods", f"PO {order.pk}")

    elif action == "invoice":
        need(user, "Manager", "Procurement")
        order = get_object_or_404(PurchaseOrder.objects.select_for_update(), pk=pk)
        form = InvoiceForm(data)
        if not order.received or hasattr(order, "invoice") or not form.is_valid():
            return "Receive goods first, then enter one invoice."
        bill = form.save(commit=False)
        bill.order = order
        bill.save()
        record(request, "supplier invoice", bill.number)

    elif action == "pay":
        need(user, "Manager")
        bill = get_object_or_404(SupplierInvoice.objects.select_for_update(), pk=pk)
        try:
            amount = Decimal(data.get("amount", ""))
        except InvalidOperation:
            return "Enter an amount."
        if not amount.is_finite() or not 0 < amount <= bill.outstanding:
            return "Amount must be within the outstanding balance."
        bill.paid += amount
        bill.save()
        record(request, "paid supplier", f"{bill.number}: {amount}")
