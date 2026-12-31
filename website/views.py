import secrets

from django import forms
from django.conf import settings
from django.contrib import messages
from django.contrib.auth import login
from django.contrib.auth.decorators import login_required
from django.core.exceptions import ValidationError
from django.db import transaction
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_POST

from accounts.models import User, record
from billing.models import room_charge, with_tax
from notifications.models import EmailLog, Subscriber, TableRequest
from notifications.signals import notify
from reservations.guest_views import FeedbackForm
from reservations.models import Guest, Reservation
from rooms.models import Hotel, Room, RoomBlock, RoomType
from .forms import ContactForm, ProfileForm, RegisterForm, SearchForm


def home(request):
    return render(request, "public_home.html", {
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
def email_login(request):
    nxt = request.POST.get("next") or request.GET.get("next") or ""
    if request.method == "POST":
        email = request.POST.get("email", "").strip().lower()
        try:
            forms.EmailField().clean(email)
        except forms.ValidationError:
            messages.error(request, "Enter a valid email.")
        else:
            user = User.objects.filter(
                is_staff=False, is_superuser=False, groups=None,
                guest_profile__email__iexact=email).first()
            if not user:
                name = request.POST.get("full_name", "").strip()[:100]
                user = User(username=f"guest-{secrets.token_hex(6)}", email=email)
                user.set_unusable_password()
                user.save()
                Guest.objects.create(user=user, email=email, phone="",
                                     full_name=name or email.split("@")[0])
            login(request, user)
            if url_has_allowed_host_and_scheme(nxt, {request.get_host()},
                                               request.is_secure()):
                return redirect(nxt)
            return redirect("my_bookings")
    return render(request, "soreti_signin.html", {"next": nxt})


@transaction.atomic
def register(request):
    form = RegisterForm(request.POST or None)
    if form.is_valid():
        user = form.save()
        data = form.cleaned_data
        user.email = data["email"]
        user.save(update_fields=["email"])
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
            return redirect("booked", pk=booking.pk)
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


def tell_hotel(subject, text):
    notify("Receptionist", subject)
    EmailLog.objects.create(to=settings.HOTEL_EMAIL, subject=subject[:150], body=text).deliver()


def contact(request):
    form = ContactForm(request.POST or None)
    if form.is_valid():
        m = form.save()
        tell_hotel(f"Message from {m.name}", f"{m.contact}\n\n{m.message}")
        messages.success(request, "Thank you. We will reply soon.")
        return redirect("contact")
    return render(request, "contact.html", {"form": form})


class TableForm(forms.ModelForm):
    class Meta:
        model = TableRequest
        fields = ["name", "email", "phone", "date", "time", "guests", "requests"]


def dining(request):
    if request.method == "POST":
        form = TableForm(request.POST)
        if form.is_valid():
            t = form.save()
            tell_hotel(f"Table request from {t.name}",
                       f"{t.date} {t.time}, {t.guests} guests, {t.phone}\n{t.requests}")
            messages.success(request, "Request received. We will call to confirm.")
        else:
            messages.error(request, "Please check the form.")
        return redirect("dining")
    return render(request, "soreti_dining.html")


@require_POST
def subscribe(request):
    email = request.POST.get("email", "").strip()
    try:
        forms.EmailField().clean(email)
    except forms.ValidationError:
        messages.error(request, "Enter a valid email.")
    else:
        Subscriber.objects.get_or_create(email=email)
        messages.success(request, "Thank you for subscribing.")
    return redirect("/preview/#news")


@login_required
def booked(request, pk):
    b = get_object_or_404(Reservation, pk=pk, guest__user=request.user)
    return render(request, "soreti_booked.html",
                  {"b": b, "total": with_tax(room_charge(b))["total"]})