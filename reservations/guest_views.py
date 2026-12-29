from django import forms
from django.db.models import Q
from django.shortcuts import get_object_or_404, redirect, render

from accounts.permissions import role_required
from .models import Feedback, Guest


class FeedbackForm(forms.ModelForm):
    class Meta:
        model = Feedback
        fields = ["kind", "message"]


@role_required("Manager", "Receptionist")
def guests(request):
    q = request.GET.get("q", "")
    found = Guest.objects.filter(
        Q(full_name__icontains=q) | Q(phone__icontains=q)).order_by("full_name")[:50]
    return render(request, "guests.html", {"guests": found, "q": q})


@role_required("Manager", "Receptionist")
def guest_detail(request, pk):
    guest = get_object_or_404(Guest, pk=pk)
    form = FeedbackForm(request.POST or None)
    if form.is_valid():
        item = form.save(commit=False)
        item.guest = guest
        item.save()
        return redirect("guest", pk=pk)
    return render(request, "guest.html", {"guest": guest, "form": form})