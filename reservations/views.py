from datetime import timedelta

from django.contrib import messages
from django.core.exceptions import ValidationError
from django.db import transaction
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_POST

from accounts.models import record
from accounts.permissions import role_required
from billing.models import Charge, Invoice, balance, nightly_rate, room_charge
from rooms.models import Room
from .forms import StayForm, TransferForm, WalkInForm
from .models import Guest, LoyaltyTransaction, Reservation
from housekeeping.models import Task

staff = role_required("Manager", "Receptionist")


@staff
def frontdesk(request):
    today = timezone.localdate()
    bookings = list(Reservation.objects.select_related("guest", "room").filter(
        status__in=Reservation.ACTIVE).order_by("check_in"))
    for b in bookings:
        b.due = balance(b)
    confirmed = [b for b in bookings if b.status == "confirmed"]
    in_house = [b for b in bookings if b.status == "checked_in"]
    groups = [
        ("Arrivals", [b for b in confirmed if b.check_in <= today]),
        ("Departures due", [b for b in in_house if b.check_out <= today]),
        ("In-house", [b for b in in_house if b.check_out > today]),
        ("Upcoming", [b for b in confirmed if b.check_in > today]),
    ]
    return render(request, "frontdesk.html", {"groups": groups})


@staff
@transaction.atomic
def walk_in(request):
    form = WalkInForm(request.POST or None)
    if form.is_valid():
        data = form.cleaned_data
        room = Room.objects.select_for_update().get(pk=data["room"].pk)
        guest = Guest.objects.filter(phone=data["phone"]).first()
        if not guest:
            guest = Guest.objects.create(full_name=data["full_name"], phone=data["phone"])
        today = timezone.localdate()
        booking = Reservation(guest=guest, room=room, check_in=today,
                              check_out=today + timedelta(days=data["nights"]))
        try:
            booking.full_clean()
        except ValidationError as error:
            transaction.set_rollback(True)
            form.add_error(None, error.messages)
        else:
            booking.save()
            record(request, "walk-in booking", booking)
            return redirect("stay", pk=booking.pk)
    return render(request, "walkin.html", {"form": form})


@staff
@transaction.atomic
def stay(request, pk):
    booking = get_object_or_404(Reservation.objects.select_for_update(),
                                pk=pk, status__in=Reservation.ACTIVE)
    details = StayForm(instance=booking)
    transfer = TransferForm()
    if request.method == "POST" and "save" in request.POST:
        details = StayForm(request.POST, instance=booking)
        if details.is_valid():
            details.save()
            record(request, "updated stay", booking)
            messages.success(request, "Saved.")
            return redirect("stay", pk=pk)
    elif request.method == "POST" and booking.status == "checked_in":
        transfer = TransferForm(request.POST)
        if transfer.is_valid():
            new = Room.objects.select_for_update().get(pk=transfer.cleaned_data["new_room"].pk)
            old = Room.objects.select_for_update().get(pk=booking.room_id)
            booking.room = new
            try:
                booking.full_clean()
            except ValidationError as error:
                booking.room = old
                transfer.add_error(None, error.messages)
            else:
                booking.save()
                old.status, old.cleaning = "available", "dirty"
                old.save()
                Task.open_for(old, "departure")
                new.status = "occupied"
                new.save()
                record(request, "moved room", f"{booking.reference}: {old} to {new}")
                messages.success(request, f"Moved to {new}.")
                return redirect("stay", pk=pk)
    return render(request, "stay.html",
                  {"booking": booking, "details": details, "transfer": transfer})


@staff
@require_POST
@transaction.atomic
def check_in(request, pk):
    booking = get_object_or_404(Reservation.objects.select_for_update(), pk=pk)
    room = Room.objects.select_for_update().get(pk=booking.room_id)
    if booking.status != "confirmed":
        messages.error(request, "Only confirmed bookings can check in.")
    elif booking.check_in > timezone.localdate():
        messages.error(request, "The arrival date has not come yet.")
    elif not booking.id_verified:
        messages.error(request, "Verify the guest's ID first (Manage).")
    elif room.status != "available" or room.cleaning != "clean":
        messages.error(request, f"{room} is not ready.")
    else:
        booking.status = "checked_in"
        booking.checked_in_at = timezone.now()
        booking.save()
        room.status = "occupied"
        room.save()
        nights = (booking.check_out - booking.check_in).days
        Charge.objects.create(
            reservation=booking,
            description=f"{room}, {nights} night(s)",
            amount=room_charge(booking),
        )
        record(request, "checked in", booking)
        messages.success(request, f"{booking.guest} checked in.")
    return redirect("frontdesk")


@staff
@require_POST
@transaction.atomic
def check_out(request, pk):
    booking = get_object_or_404(Reservation.objects.select_for_update(), pk=pk)
    if booking.status != "checked_in":
        messages.error(request, "This guest is not checked in.")
    elif balance(booking) > 0:
        messages.error(request, f"Unpaid balance: {balance(booking)} ETB.")
    else:
        booking.status = "checked_out"
        booking.checked_out_at = timezone.now()
        booking.save()
        bill_record = Invoice.issue(booking)
        points = int(bill_record.subtotal // 100)
        if points > 0:
            LoyaltyTransaction.objects.create(
                guest=booking.guest, points=points, reason=booking.reference)
        room = Room.objects.select_for_update().get(pk=booking.room_id)
        room.status = "available"
        room.cleaning = "dirty"
        room.save()
        Task.open_for(room, "departure")
        record(request, "checked out", booking)
        messages.success(request, f"{booking.guest} checked out.")
        return redirect("bill", pk=pk)
    return redirect("frontdesk")


@staff
@require_POST
@transaction.atomic
def close_booking(request, pk, new_status):
    booking = get_object_or_404(Reservation.objects.select_for_update(), pk=pk)
    today = timezone.localdate()
    if booking.status != "confirmed":
        messages.error(request, "Only confirmed bookings can be changed.")
    elif new_status == "no_show" and booking.check_in > today:
        messages.error(request, "The arrival date has not come yet.")
    else:
        asked = booking.cancel_requested_on or today
        late = new_status == "no_show" or asked > booking.free_cancel_until
        booking.status = new_status
        booking.save()
        if late:
            Charge.objects.create(reservation=booking, amount=nightly_rate(booking),
                                  description="Cancellation fee (one night)")
            Invoice.issue(booking)
        record(request, booking.get_status_display().lower(), booking)
        messages.success(request, f"{booking.reference}: {booking.get_status_display()}.")
        if late or balance(booking) < 0:
            return redirect("bill", pk=pk)
    return redirect("frontdesk")