from django import forms
from .models import Charge, Payment


class ChargeForm(forms.ModelForm):
    class Meta:
        model = Charge
        fields = ["description", "amount"]


class PaymentForm(forms.ModelForm):
    class Meta:
        model = Payment
        fields = ["amount", "method"]