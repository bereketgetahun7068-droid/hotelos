
from django import forms

from .models import Charge, Payment, Refund


class ChargeForm(forms.ModelForm):
    class Meta:
        model = Charge
        fields = ["description", "amount", "payer"]


class PaymentForm(forms.ModelForm):
    class Meta:
        model = Payment
        fields = ["amount", "method", "reference", "payer"]


class RefundForm(forms.ModelForm):
    class Meta:
        model = Refund
        fields = ["payment", "amount", "reason"]

    def __init__(self, *args, booking, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["payment"].queryset = booking.payments.all()
