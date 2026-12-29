from django.utils import timezone
from django.contrib import messages
from django.db import transaction
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from accounts.models import record
from accounts.permissions import role_required
from billing.models import Charge, balance
from rooms.models import Room
from .models import Reservation


@role_required("Manager", "Receptionist")
def frontdesk(request):
    bookings = Reservation.objects.select_related("guest", "room").filter(
        status__in=Reservation.ACTIVE).order_by("check_in")
    return render(request, "frontdesk.html", {"bookings": bookings})


@role_required("Manager", "Receptionist")
@require_POST
@transaction.atomic
def check_in(request, pk):
    booking = get_object_or_404(Reservation.objects.select_for_update(), pk=pk)
    room = Room.objects.select_for_update().get(pk=booking.room_id)
    if booking.status != "confirmed":
        messages.error(request, "Only confirmed bookings can check in.")
    elif room.status != "available" or room.cleaning != "clean":
        messages.error(request, f"{room} is not ready.")
    else:
        booking.status = "checked_in"
        booking.save()
        room.status = "occupied"
        room.save()
        nights = (booking.check_out - booking.check_in).days
        Charge.objects.create(
            reservation=booking,
            description=f"{room}, {nights} night(s)",
            amount=nights * room.room_type.price,
        )
        record(request, "checked in", booking)
        messages.success(request, f"{booking.guest} checked in.")
    return redirect("frontdesk")


@role_required("Manager", "Receptionist")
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
        booking.save()
        room = Room.objects.select_for_update().get(pk=booking.room_id)
        room.status = "available"
        room.cleaning = "dirty"
        room.save()
        record(request, "checked out", booking)
        messages.success(request, f"{booking.guest} checked out.")
    return redirect("frontdesk")
@role_required("Manager", "Receptionist")
@require_POST
@transaction.atomic
def close_booking(request, pk, new_status):
    booking = get_object_or_404(Reservation.objects.select_for_update(), pk=pk)
    if booking.status != "confirmed":
        messages.error(request, "Only confirmed bookings can be changed.")
    elif new_status == "no_show" and booking.check_in > timezone.localdate():
        messages.error(request, "The arrival date has not come yet.")
    else:
        booking.status = new_status
        booking.save()
        record(request, booking.get_status_display().lower(), booking)
        messages.success(request, f"{booking.reference}: {booking.get_status_display()}.")
    return redirect("frontdesk")