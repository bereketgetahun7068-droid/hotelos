from decimal import Decimal

from django import forms
from django.contrib import messages
from django.db import transaction
from django.shortcuts import get_object_or_404, redirect, render

from accounts.models import record
from accounts.permissions import role_required
from billing.models import Charge, totals, with_tax
from reservations.models import Guest, LoyaltyTransaction, Reservation
from .models import (Facility, LaundryEvent, LaundryLine, LaundryOrder,
                     LaundryPrice, ServiceBooking)


def in_house():
    return Reservation.objects.filter(status="checked_in")


def date_input():
    return forms.DateInput(attrs={"type": "date"})


class BookingForm(forms.ModelForm):
    reservation = forms.ModelChoiceField(in_house(), required=False, label="Hotel guest")

    class Meta:
        model = ServiceBooking
        fields = ["facility", "reservation", "customer", "date", "start", "end", "people"]
        widgets = {"date": date_input(),
                   "start": forms.TimeInput(attrs={"type": "time"}),
                   "end": forms.TimeInput(attrs={"type": "time"})}


class LaundryForm(forms.ModelForm):
    reservation = forms.ModelChoiceField(in_house(), label="Hotel guest")

    class Meta:
        model = LaundryOrder
        fields = ["reservation", "expected"]
        widgets = {"expected": date_input()}


class LineForm(forms.Form):
    item = forms.ModelChoiceField(LaundryPrice.objects.all())
    quantity = forms.IntegerField(min_value=1, max_value=200)


class RedeemForm(forms.Form):
    reservation = forms.ModelChoiceField(in_house())
    points = forms.IntegerField(min_value=1, help_text="1 point = 1 ETB")


@role_required("Manager", "Receptionist", "Laundry")
@transaction.atomic
def board(request):
    if request.method == "POST":
        error = handle(request, request.POST.get("action"))
        if error:
            messages.error(request, error)
        return redirect("services")
    return render(request, "services.html", {
        "booking_form": BookingForm(prefix="b"), "laundry_form": LaundryForm(prefix="l"),
        "line_form": LineForm(), "redeem_form": RedeemForm(prefix="r"),
        "bookings": ServiceBooking.objects.filter(status="booked").order_by("date", "start"),
        "orders": LaundryOrder.objects.exclude(status="delivered").order_by("expected")})


def handle(request, action):
    data, pk = request.POST, request.POST.get("pk") or 0
    desk = request.user.can_desk

    if action == "book" and desk:
        Facility.objects.select_for_update().filter(pk=data.get("b-facility") or 0).first()
        form = BookingForm(data, prefix="b")
        if not form.is_valid():
            return " ".join(e for errors in form.errors.values() for e in errors)
        record(request, "service booking", form.save().customer)

    elif action in ["done", "cancel"] and desk:
        b = get_object_or_404(ServiceBooking.objects.select_for_update(),
                              pk=pk, status="booked")
        if action == "cancel":
            b.status = "cancelled"
        else:
            if b.reservation:
                if not in_house().select_for_update().filter(pk=b.reservation_id).exists():
                    return "That guest is not checked in."
                b.charge = Charge.objects.create(
                    reservation=b.reservation, description=b.facility.name,
                    amount=b.facility.price)
            else:
                b.method = data.get("method", "")
                b.price = b.facility.price
                if b.method not in ["cash", "bank"]:
                    return "Choose how the customer paid."
            b.status = "done"
        b.save()
        record(request, f"service {action}", b.customer)

    elif action == "laundry":
        form = LaundryForm(data, prefix="l")
        if not form.is_valid():
            return "Check the laundry order."
        order = form.save()
        LaundryEvent.objects.create(order=order, status=order.status)

    elif action == "line":
        order = get_object_or_404(LaundryOrder.objects.select_for_update(),
                                  pk=pk, status="received")
        form = LineForm(data)
        if not form.is_valid():
            return "Check the item and quantity."
        LaundryLine.objects.create(order=order, unit_price=form.cleaned_data["item"].price,
                                   **form.cleaned_data)

    elif action == "next":
        order = get_object_or_404(LaundryOrder.objects.select_for_update(), pk=pk)
        if data.get("from") != order.status or order.status == "delivered":
            return "Already updated."
        if order.status == "received":
            if not order.total:
                return "Add items first."
            if not in_house().select_for_update().filter(pk=order.reservation_id).exists():
                return "That guest is not checked in."
            order.charge = Charge.objects.create(
                reservation=order.reservation, description=f"Laundry {order.pk}",
                amount=order.total)
        order.status = {"received": "washing", "washing": "finishing",
                        "finishing": "delivered"}[order.status]
        order.save()
        LaundryEvent.objects.create(order=order, status=order.status)
        record(request, f"laundry {order.status}", order.pk)

    elif action == "redeem" and desk:
        form = RedeemForm(data, prefix="r")
        if not form.is_valid():
            return "Check the points."
        booking = in_house().select_for_update().get(pk=form.cleaned_data["reservation"].pk)
        guest = Guest.objects.select_for_update().get(pk=booking.guest_id)
        points = form.cleaned_data["points"]
        value = Decimal(points)
        if points > guest.points or with_tax(value)["total"] > totals(booking)["balance"]:
            return "Not enough points, or more than the balance."
        Charge.objects.create(reservation=booking, description="Loyalty discount",
                              amount=-value)
        LoyaltyTransaction.objects.create(guest=guest, points=-points,
                                          reason=f"Redeemed on {booking.reference}")
        record(request, "redeemed points", f"{points}, {booking}")