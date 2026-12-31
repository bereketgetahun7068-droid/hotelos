
from django.db import transaction
from django.shortcuts import get_object_or_404, redirect, render

from accounts.models import record
from accounts.permissions import role_required
from reservations.models import Reservation
from .forms import ChargeForm, PaymentForm, RefundForm
from .models import Invoice, by_payer, room_charge, totals, with_tax

staff = role_required("Manager", "Receptionist")


@staff
@transaction.atomic
def bill(request, pk):
    bookings = Reservation.objects.all()
    if request.method == "POST":
        bookings = bookings.select_for_update()
    booking = get_object_or_404(bookings, pk=pk)
    t = totals(booking)
    if booking.status == "confirmed":
        limit = with_tax(room_charge(booking))["total"] - t["paid"]
    else:
        limit = t["balance"]

    forms = {}
    if booking.status == "checked_in":
        forms["charge"] = ChargeForm
    if booking.status in ["confirmed", "checked_in"] or t["balance"] > 0:
        forms["payment"] = PaymentForm
    if request.user.can_manage and booking.payments.exists():
        forms["refund"] = RefundForm

    bound = {}
    for kind, form_class in forms.items():
        data = request.POST if f"add_{kind}" in request.POST else None
        extra = {"booking": booking} if kind == "refund" else {}
        form = bound[kind] = form_class(data, prefix=kind, **extra)
        if data is None or not form.is_valid():
            continue
        item = form.save(commit=False)
        if kind == "payment" and item.amount > limit:
            form.add_error("amount", f"The most you can take is {limit} ETB.")
            continue
        if kind == "refund":
            item.created_by = request.user
        else:
            item.reservation = booking
        item.save()
        record(request, f"added {kind}", f"{item.amount} ETB, {booking}")
        return redirect("bill", pk=pk)

    return render(request, "bill.html", {
        "booking": booking, "t": t, "payers": by_payer(booking), "forms": bound,
        "invoice": Invoice.objects.filter(reservation=booking).first()})


@staff
def invoice(request, pk):
    item = get_object_or_404(Invoice, pk=pk)
    return render(request, "invoice.html", {"invoice": item, "booking": item.reservation})
