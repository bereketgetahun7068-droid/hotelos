from django.contrib import messages
from django.contrib.auth import login
from django.contrib.auth.decorators import login_required
from django.core.exceptions import ValidationError
from django.db import transaction
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_POST

from accounts.models import record
from billing.models import with_tax
from notifications.signals import notify
from reservations.guest_views import FeedbackForm
from reservations.models import Guest, Reservation
from rooms.models import Hotel, Room, RoomBlock, RoomType
from .forms import ContactForm, ProfileForm, RegisterForm, SearchForm


def home(request):
    return render(request, "home.html", {
        "hotel": Hotel.objects.first(), "types": RoomType.objects.order_by("price")})


def free_rooms(check_in, check_out, guests):
    booked = Reservation.objects.filter(
        status__in=Reservation.ACTIVE, check_in__lt=check_out,
        check_out__gt=check_in).values("room_id")
    blocked = RoomBlock.objects.filter(
        start__lt=check_out, end__gt=check_in).values("room_id")
    return (Room.objects.filter(room_type__capacity__gte=guests)
            .exclude(status="maintenance").exclude(pk__in=booked)
            .exclude(pk__in=blocked).select_related("room_type").order_by("number"))


def search(request):
    form = SearchForm(request.GET or None)
    rooms = []
    if form.is_valid():
        data = form.cleaned_data
        nights = (data["check_out"] - data["check_in"]).days
        rooms = list(free_rooms(data["check_in"], data["check_out"], data["guests"]))
        for room in rooms:
            room.total = with_tax(nights * room.room_type.price)["total"]
    return render(request, "search.html", {"form": form, "rooms": rooms})


@transaction.atomic
def register(request):
    form = RegisterForm(request.POST or None)
    if form.is_valid():
        user = form.save()
        data = form.cleaned_data
        Guest.objects.create(user=user, full_name=data["full_name"],
                             phone=data["phone"], email=data["email"])
        login(request, user)
        return redirect("search")
    return render(request, "register.html", {"form": form})


@login_required
@require_POST
@transaction.atomic
def book(request, pk):
    guest = Guest.objects.select_for_update().filter(user=request.user).first()
    form = SearchForm(request.POST)
    if not guest:
        messages.error(request, "Please register a guest account to book online.")
    elif not form.is_valid():
        messages.error(request, "Please search again with valid dates.")
    elif guest.reservation_set.filter(status="confirmed").count() >= 3:
        messages.error(request, "You already have 3 upcoming bookings.")
    else:
        data = form.cleaned_data
        room = get_object_or_404(Room.objects.select_for_update(), pk=pk)
        booking = Reservation(
            guest=guest, room=room, check_in=data["check_in"],
            check_out=data["check_out"], source="website",
            special_requests=request.POST.get("requests", "")[:500])
        try:
            if not free_rooms(data["check_in"], data["check_out"],
                              data["guests"]).filter(pk=pk).exists():
                raise ValidationError("That room is no longer available.")
            booking.full_clean()
        except ValidationError as error:
            messages.error(request, " ".join(error.messages))
        else:
            booking.save()
            record(request, "online booking", booking)
            messages.success(request, f"Booked. Your reference is {booking.reference}.")
            return redirect("my_bookings")
    return redirect("search")


@login_required
def my_bookings(request):
    guest = get_object_or_404(Guest, user=request.user)
    profile = ProfileForm(instance=guest, prefix="profile")
    feedback = FeedbackForm(prefix="feedback")
    if "save_profile" in request.POST:
        profile = ProfileForm(request.POST, instance=guest, prefix="profile")
        if profile.is_valid():
            profile.save()
            return redirect("my_bookings")
    elif "send" in request.POST:
        feedback = FeedbackForm(request.POST, prefix="feedback")
        if feedback.is_valid():
            item = feedback.save(commit=False)
            item.guest = guest
            item.save()
            messages.success(request, "Sent to our staff.")
            return redirect("my_bookings")
    return render(request, "my_bookings.html", {
        "guest": guest, "profile": profile, "feedback": feedback,
        "bookings": guest.reservation_set.select_related("room").order_by("-check_in")})


@login_required
@require_POST
def request_cancel(request, pk):
    booking = get_object_or_404(
        Reservation, pk=pk, guest__user=request.user, status="confirmed")
    booking.cancel_requested = True
    booking.cancel_requested_on = timezone.localdate()
    booking.save(update_fields=["cancel_requested", "cancel_requested_on"])
    record(request, "asked to cancel", booking)
    return redirect("my_bookings")


def contact(request):
    form = ContactForm(request.POST or None)
    if form.is_valid():
        item = form.save()
        notify("Receptionist", f"Contact message from {item.name}")
        messages.success(request, "Thank you. We will reply soon.")
        return redirect("contact")
    return render(request, "contact.html", {"form": form})