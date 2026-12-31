from django import forms

from .models import Item, Location, PurchaseRequest, Quotation, SupplierInvoice


class MoveForm(forms.Form):
    action = forms.ChoiceField(choices=[
        ("issue", "Issue"), ("transfer", "Transfer"), ("count", "Count (manager)")])
    item = forms.ModelChoiceField(Item.objects.all())
    location = forms.ModelChoiceField(Location.objects.all())
    to_location = forms.ModelChoiceField(Location.objects.all(), required=False)
    quantity = forms.DecimalField(min_value=0, max_digits=12, decimal_places=3)
    reason = forms.CharField(max_length=100)


class RequestForm(forms.ModelForm):
    class Meta:
        model = PurchaseRequest
        fields = ["item", "quantity", "reason"]


class QuoteForm(forms.ModelForm):
    class Meta:
        model = Quotation
        fields = ["supplier", "unit_price", "delivery_days"]


class ReceiveForm(forms.Form):
    location = forms.ModelChoiceField(Location.objects.all())
    quantity = forms.DecimalField(min_value=0.001, max_digits=12, decimal_places=3)
    batch = forms.CharField(max_length=30, required=False)
    expiry = forms.DateField(required=False,
                             widget=forms.DateInput(attrs={"type": "date"}))
    condition = forms.CharField(max_length=100, required=False)


class InvoiceForm(forms.ModelForm):
    class Meta:
        model = SupplierInvoice
        fields = ["number", "amount"]

class RequestLineForm(forms.Form):
    item = forms.ModelChoiceField(Item.objects.all())
    quantity = forms.DecimalField(min_value=0.001, max_digits=12, decimal_places=3)


RequestLines = forms.formset_factory(RequestLineForm, extra=5)