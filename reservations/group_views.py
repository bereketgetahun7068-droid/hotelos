import uuid

from django import forms
from django.contrib import messages
from django.core.exceptions import ValidationError
from django.db import transaction
from django.shortcuts import redirect, render
from django.utils import timezone

from accounts.models import record
from accounts.permissions import role_required
from rooms.models import Room
from .models import Guest, Reservation


class GroupForm(forms.Form):
    guest = forms.ModelChoiceField(Guest.objects.order_by("full_name"))
    rooms = forms.ModelMultipleChoiceField(
        Room.objects.exclude(status="maintenance").order_by("number"),
        widget=forms.CheckboxSelectMultiple)
    check_in = forms.DateField(widget=forms.DateInput(attrs={"type": "date"}))
    check_out = forms.DateField(widget=forms.DateInput(attrs={"type": "date"}))


@role_required("Manager", "Receptionist")
@transaction.atomic
def group_booking(request):
    form = GroupForm(request.POST or None)
    if form.is_valid():
        data = form.cleaned_data
        if data["check_in"] < timezone.localdate():
            form.add_error("check_in", "Arrival cannot be in the past.")
        else:
            code = "GR-" + uuid.uuid4().hex[:6].upper()
            ids = [r.pk for r in data["rooms"]]
            try:
                with transaction.atomic():
                    for room in Room.objects.select_for_update().filter(pk__in=ids).order_by("pk"):
                        booking = Reservation(
                            guest=data["guest"], room=room, check_in=data["check_in"],
                            check_out=data["check_out"], group_code=code, source="phone")
                        booking.full_clean()
                        booking.save()
                        record(request, "group booking", booking)
            except ValidationError as error:
                form.add_error(None, f"{room}: {' '.join(error.messages)}")
            else:
                messages.success(request, f"Group {code} booked.")
                return redirect("frontdesk")
    return render(request, "group.html", {"form": form})