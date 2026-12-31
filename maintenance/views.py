from datetime import timedelta

from django import forms
from django.contrib import messages
from django.db import transaction
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone

from accounts.models import User, record
from accounts.permissions import role_required
from rooms.models import Room
from .models import Job, Schedule


class JobForm(forms.ModelForm):
    class Meta:
        model = Job
        fields = ["room", "asset", "description", "priority", "unsafe", "photo_link"]

    def clean(self):
        data = super().clean()
        room = data.get("room")
        if data.get("unsafe") and room and room.status == "occupied":
            raise forms.ValidationError("Move the guest to another room first.")
        return data


class CostForm(forms.ModelForm):
    class Meta:
        model = Job
        fields = ["parts_cost", "labor_cost"]


@role_required("Manager", "Maintenance", "Receptionist", "Housekeeper")
@transaction.atomic
def board(request):
    user = request.user
    form = JobForm(request.POST if "report" in request.POST else None)
    if "report" in request.POST and form.is_valid():
        job = form.save()
        if job.unsafe and job.room:
            job.room.status = "maintenance"
            job.room.save()
        record(request, "maintenance request", job.description)
        return redirect("maintenance")
    if "due" in request.POST and user.can_manage:
        today = timezone.localdate()
        for s in Schedule.objects.select_for_update().filter(next_due__lte=today):
            Job.objects.create(asset=s.asset, room=s.asset.room, description=s.task)
            s.next_due = today + timedelta(days=s.every_days)
            s.save()
        return redirect("maintenance")
    if "job" in request.POST:
        error = advance(request, get_object_or_404(
            Job.objects.select_for_update(), pk=request.POST["job"]))
        if error:
            messages.error(request, error)
        return redirect("maintenance")
    jobs = Job.objects.exclude(status="closed").select_related("room", "asset", "assigned_to")
    return render(request, "maintenance.html", {
        "form": form, "jobs": jobs.order_by("-pk"), "cost": CostForm(),
        "staff": User.objects.filter(groups__name="Maintenance", is_active=True)})


def advance(request, job):
    user, action = request.user, request.POST.get("action")
    mine = job.assigned_to == user or user.can_manage
    if action == "assign" and user.can_manage and job.status in ["open", "assigned"]:
        job.assigned_to = User.objects.filter(
            pk=request.POST.get("user") or 0, groups__name="Maintenance").first()
        if not job.assigned_to:
            return "Choose a technician."
        job.status = "assigned"
    elif action == "start" and mine and job.status == "assigned":
        job.status = "in_progress"
    elif action == "complete" and mine and job.status == "in_progress":
        cost = CostForm(request.POST, instance=job)
        if not cost.is_valid():
            return "Check the costs."
        job.status = "completed"
    elif action == "close" and user.can_manage and job.status == "completed":
        job.status = "closed"
        if job.unsafe and job.room:
            room = Room.objects.select_for_update().get(pk=job.room_id)
            others = Job.objects.filter(room=room, unsafe=True).exclude(
                status="closed").exclude(pk=job.pk)
            if not others.exists() and room.status == "maintenance":
                room.status, room.cleaning = "available", "dirty"
                room.save()
    else:
        return "That step is not allowed."
    job.save()
    record(request, f"job {action}", job.description)