from django import forms

from rooms.models import Room
from .models import Reservation


def ready_rooms():
    return Room.objects.filter(status="available", cleaning="clean").order_by("number")


class WalkInForm(forms.Form):
    full_name = forms.CharField(max_length=100)
    phone = forms.CharField(max_length=20)
    room = forms.ModelChoiceField(queryset=ready_rooms())
    nights = forms.IntegerField(min_value=1, max_value=60, initial=1)


class StayForm(forms.ModelForm):
    class Meta:
        model = Reservation
        fields = ["id_verified", "key_card", "late_checkout", "rate_plan", "promo"]
        widgets = {"late_checkout": forms.TimeInput(attrs={"type": "time"})}


class TransferForm(forms.Form):
    new_room = forms.ModelChoiceField(queryset=ready_rooms())