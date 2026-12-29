from django.db import transaction
from django.shortcuts import get_object_or_404, redirect, render

from accounts.models import record
from accounts.permissions import role_required
from reservations.models import Reservation
from .forms import ChargeForm, PaymentForm
from .models import balance


@role_required("Manager", "Receptionist")
@transaction.atomic
def bill(request, pk):
    bookings = Reservation.objects.all()
    if request.method == "POST":
        bookings = bookings.select_for_update()
    booking = get_object_or_404(bookings, pk=pk)
    forms = {"charge": ChargeForm(prefix="charge"), "payment": PaymentForm(prefix="payment")}

    if request.method == "POST" and booking.status == "checked_in":
        kind = "charge" if "add_charge" in request.POST else "payment"
        form_class = ChargeForm if kind == "charge" else PaymentForm
        form = form_class(request.POST, prefix=kind)
        forms[kind] = form
        if form.is_valid():
            item = form.save(commit=False)
            if kind == "payment" and item.amount > balance(booking):
                form.add_error("amount", "Payment is more than the balance.")
            else:
                item.reservation = booking
                item.save()
                record(request, f"added {kind}", f"{item.amount} ETB, {booking}")
                return redirect("bill", pk=pk)

    return render(request, "bill.html", {
        "booking": booking, "balance": balance(booking), "forms": forms})