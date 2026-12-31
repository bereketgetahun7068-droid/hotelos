from datetime import timedelta

from django.contrib.auth.decorators import login_required
from django.shortcuts import redirect, render
from django.utils import timezone

from reservations.models import Reservation
from .models import EmailLog
from .signals import email


@login_required
def inbox(request):
    if request.method == "POST":
        if "read" in request.POST:
            request.user.notification_set.update(read=True)
        elif "remind" in request.POST and request.user.can_desk:
            tomorrow = timezone.localdate() + timedelta(days=1)
            for b in Reservation.objects.filter(status="checked_in", check_out=tomorrow):
                subject = "Departure reminder"
                if not EmailLog.objects.filter(subject=f"{subject}: {b.reference}").exists():
                    email(b, subject)
        elif "retry" in request.POST and request.user.can_manage:
            for log in EmailLog.objects.filter(sent=False, attempts__lt=5):
                log.deliver()
        return redirect("notifications")
    return render(request, "notifications.html", {
        "items": request.user.notification_set.order_by("-pk")[:50]})