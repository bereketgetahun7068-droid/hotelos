from django.contrib.admin.views.decorators import staff_member_required
from django.shortcuts import render
from .models import Room


@staff_member_required
def dashboard(request):
    labels, counts, numbers = [], [], []
    for value, label in Room.STATUS:
        rooms = Room.objects.filter(status=value).order_by("number")
        labels.append(label)
        counts.append(rooms.count())
        numbers.append([room.number for room in rooms])
    data = {"labels": labels, "counts": counts, "numbers": numbers}
    return render(request, "dashboard.html", {"data": data})