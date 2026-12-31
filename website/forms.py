from datetime import timedelta

from django import forms
from django.contrib.auth.forms import UserCreationForm
from django.utils import timezone

from accounts.models import User
from reservations.models import Guest


class RegisterForm(UserCreationForm):
    full_name = forms.CharField(max_length=100)
    phone = forms.CharField(max_length=20)
    email = forms.EmailField(required=False)

    class Meta(UserCreationForm.Meta):
        model = User
        fields = ("username",)


class SearchForm(forms.Form):
    check_in = forms.DateField(widget=forms.DateInput(attrs={"type": "date"}))
    check_out = forms.DateField(widget=forms.DateInput(attrs={"type": "date"}))
    guests = forms.IntegerField(min_value=1, max_value=10, initial=1)

    def clean(self):
        data = super().clean()
        start, end = data.get("check_in"), data.get("check_out")
        if start and end:
            today = timezone.localdate()
            if start < today or start > today + timedelta(days=365):
                raise forms.ValidationError("Choose an arrival date within the next year.")
            if not 1 <= (end - start).days <= 30:
                raise forms.ValidationError("A stay must be 1 to 30 nights.")
        return data


class ProfileForm(forms.ModelForm):
    class Meta:
        model = Guest
        fields = ["phone", "email", "contact_preference", "marketing_consent"]

from notifications.models import ContactMessage


class ContactForm(forms.ModelForm):
    class Meta:
        model = ContactMessage
        fields = ["name", "contact", "message"]