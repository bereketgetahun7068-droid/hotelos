from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from accounts.models import record
from accounts.permissions import role_required
from .models import Room


@role_required("Manager")
def dashboard(request):
    labels, counts, numbers = [], [], []
    for value, label in Room.STATUS:
        rooms = Room.objects.filter(status=value).order_by("number")
        labels.append(label)
        counts.append(rooms.count())
        numbers.append([room.number for room in rooms])
    data = {"labels": labels, "counts": counts, "numbers": numbers}
    return render(request, "dashboard.html", {"data": data})


@role_required("Manager", "Housekeeper")
def housekeeping(request):
    rooms = Room.objects.filter(cleaning="dirty").order_by("number")
    return render(request, "housekeeping.html", {"rooms": rooms})


@role_required("Manager", "Housekeeper")
@require_POST
def mark_clean(request, pk):
    room = get_object_or_404(Room, pk=pk)
    room.cleaning = "clean"
    room.save(update_fields=["cleaning"])
    record(request, "marked clean", room)
    return redirect("housekeeping")