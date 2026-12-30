from django import forms

from reservations.models import Reservation
from .models import MenuItem, Modifier, Order


class OrderForm(forms.ModelForm):
    reservation = forms.ModelChoiceField(
        queryset=Reservation.objects.filter(status="checked_in"),
        required=False, label="Guest room")

    class Meta:
        model = Order
        fields = ["outlet", "kind", "table", "reservation"]

    def clean(self):
        data = super().clean()
        table = data.get("table")
        if data.get("kind") == "dine_in" and not table:
            raise forms.ValidationError("Choose a table.")
        if data.get("kind") == "room" and not data.get("reservation"):
            raise forms.ValidationError("Choose the guest room.")
        if table and table.outlet != data.get("outlet"):
            raise forms.ValidationError("That table is in another outlet.")
        return data


class ItemForm(forms.Form):
    item = forms.ModelChoiceField(MenuItem.objects.filter(available=True))
    modifier = forms.ModelChoiceField(Modifier.objects.all(), required=False)
    quantity = forms.IntegerField(min_value=1, max_value=50, initial=1)
    note = forms.CharField(max_length=100, required=False)

    def clean(self):
        data = super().clean()
        if data.get("modifier") and data["modifier"].item != data.get("item"):
            raise forms.ValidationError("That extra belongs to another item.")
        return data


class SettleForm(forms.Form):
    method = forms.ChoiceField(choices=Order.METHODS)
    reference = forms.CharField(max_length=50, required=False, label="Bank reference")


class CashForm(forms.Form):
    amount = forms.DecimalField(min_value=0, max_digits=10, decimal_places=2)


class MovementForm(forms.Form):
    amount = forms.DecimalField(max_digits=10, decimal_places=2)
    reason = forms.CharField(max_length=100)