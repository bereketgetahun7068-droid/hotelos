from django import forms
from django.contrib import messages
from django.core.exceptions import PermissionDenied
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone

from accounts.models import record
from accounts.permissions import role_required
from .models import Attendance, Employee, Leave


class LeaveForm(forms.ModelForm):
    class Meta:
        model = Leave
        fields = ["start", "end", "reason"]
        widgets = {"start": forms.DateInput(attrs={"type": "date"}),
                   "end": forms.DateInput(attrs={"type": "date"})}


@role_required("Manager", "HR", "Receptionist", "Housekeeper", "Waiter", "Chef",
               "Storekeeper", "Procurement", "Maintenance", "Laundry")
def my_work(request):
    me = Employee.objects.filter(user=request.user).first()
    approver = request.user.has_role("Manager", "HR")
    today = timezone.localdate()
    form = LeaveForm(request.POST if "leave" in request.POST else None)

    if request.method == "POST":
        action = next((a for a in ["in", "out", "approve", "reject"] if a in request.POST), None)
        if action in ["approve", "reject"]:
            if not approver:
                raise PermissionDenied
            leave = get_object_or_404(Leave, pk=request.POST.get(action), status="pending")
            if leave.employee == me:
                messages.error(request, "You cannot decide your own leave.")
            else:
                leave.status = "approved" if action == "approve" else "rejected"
                leave.save()
                record(request, f"{action} leave", leave.employee)
        elif me and action == "in":
            Attendance.objects.get_or_create(
                employee=me, date=today, defaults={"time_in": timezone.now()})
        elif me and action == "out":
            Attendance.objects.filter(employee=me, time_out=None).update(time_out=timezone.now())
        elif me and form.is_valid():
            form.instance.employee = me
            form.save()
        else:
            return render(request, "staff.html", {"me": me, "form": form})
        return redirect("my_work")

    return render(request, "staff.html", {
        "me": me, "form": form, "approver": approver,
        "shifts": me.shiftassignment_set.filter(date__gte=today).order_by("date") if me else [],
        "leaves": me.leave_set.order_by("-start") if me else [],
        "pending": Leave.objects.filter(status="pending") if approver else [],
        "present": Attendance.objects.filter(date=today) if approver else []})