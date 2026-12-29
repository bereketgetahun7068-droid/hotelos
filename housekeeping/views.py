from django.db import transaction
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_POST

from accounts.models import User, record
from accounts.permissions import role_required
from rooms.models import Room
from .models import LostItem, Task

cleaners = role_required("Manager", "Housekeeper")


@cleaners
def board(request):
    tasks = Task.objects.exclude(status="inspected").select_related(
        "room", "assigned_to").order_by("room__number")
    if not request.user.can_manage:
        tasks = tasks.filter(assigned_to=request.user)
    return render(request, "housekeeping.html", {
        "tasks": tasks,
        "staff": User.objects.filter(groups__name="Housekeeper", is_active=True),
        "rooms": Room.objects.order_by("number"),
        "lost": LostItem.objects.filter(returned=False).select_related("room"),
    })


@role_required("Manager")
@require_POST
@transaction.atomic
def generate(request):
    today = timezone.localtime().replace(hour=0, minute=0, second=0, microsecond=0)
    for room in Room.objects.filter(cleaning="dirty").exclude(status="occupied"):
        Task.open_for(room, "departure")
    for room in Room.objects.filter(status="occupied"):
        if not Task.objects.filter(room=room, created_at__gte=today).exists():
            Task.open_for(room, "stayover")
    return redirect("housekeeping")


@cleaners
@require_POST
@transaction.atomic
def task_action(request, pk):
    task = get_object_or_404(Task.objects.select_for_update(), pk=pk)
    manager = request.user.can_manage
    if not manager and task.assigned_to != request.user:
        return redirect("housekeeping")
    action = request.POST.get("action")
    note = request.POST.get("note", "")[:200]

    if action == "assign" and manager and task.status in ["pending", "assigned"]:
        task.assigned_to = get_object_or_404(
            User, pk=request.POST.get("user") or 0, groups__name="Housekeeper")
        task.status = "assigned"
    elif action == "start" and task.status == "assigned":
        task.status = "in_progress"
    elif action == "complete" and task.status == "in_progress":
        task.status, task.defects = "completed", note
    elif action == "pass" and manager and task.status == "completed":
        task.status, task.inspection_note = "inspected", note
        task.room.cleaning = "clean"
        task.room.save()
    elif action == "fail" and manager and task.status == "completed":
        task.status = "assigned" if task.assigned_to else "pending"
        task.inspection_note = note
    else:
        return redirect("housekeeping")

    task.save()
    record(request, f"task {action}", task.room)
    return redirect("housekeeping")


@cleaners
@require_POST
def found(request):
    room = get_object_or_404(Room, pk=request.POST.get("room") or 0)
    description = request.POST.get("description", "").strip()[:200]
    if description:
        LostItem.objects.create(room=room, description=description, found_by=request.user)
        record(request, "found item", room)
    return redirect("housekeeping")