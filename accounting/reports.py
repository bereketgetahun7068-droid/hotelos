from datetime import timedelta

from django.shortcuts import render
from django.utils import timezone
from django.utils.dateparse import parse_date

from accounts.permissions import role_required
from billing.models import room_charge
from reservations.models import Reservation
from rooms.models import Room
from .views import balances


def read(value, default):
    try:
        return parse_date(value or "") or default
    except ValueError:
        return default


@role_required("Manager", "Accountant", "Owner")
def reports(request):
    today = timezone.localdate()
    end = read(request.GET.get("end"), today)
    start = read(request.GET.get("start"), end - timedelta(days=29))
    if not 0 <= (end - start).days <= 366:
        start = end - timedelta(days=29)
    days = [start + timedelta(days=i) for i in range((end - start).days + 1)]

    stays = list(Reservation.objects.filter(check_in__lte=end, check_out__gt=start)
                 .select_related("room__room_type", "rate_plan", "promo", "guest__corporate"))
    sold = [r for r in stays if r.status in ["checked_in", "checked_out"]]
    nights, revenue = 0, 0
    for r in sold:
        n = (min(r.check_out, end + timedelta(days=1)) - max(r.check_in, start)).days
        nights += n
        revenue += room_charge(r) / (r.check_out - r.check_in).days * n
    available = Room.objects.count() * len(days)
    rooms = max(Room.objects.count(), 1)

    sources = {}
    for r in stays:
        sources[r.get_source_display()] = sources.get(r.get_source_display(), 0) + 1
    rows = balances(start, end)
    chart = {
        "days": [str(d) for d in days],
        "occupancy": [round(100 * sum(r.check_in <= d < r.check_out for r in sold) / rooms, 1)
                      for d in days],
        "sources": list(sources), "counts": list(sources.values()),
        "departments": [r["account__name"] for r in rows if r["account__kind"] == "income"],
        "amounts": [float(r["net"]) for r in rows if r["account__kind"] == "income"]}

    return render(request, "reports.html", {
        "start": start, "end": end, "chart": chart, "nights": nights,
        "occupancy": round(100 * nights / available, 1) if available else 0,
        "adr": round(revenue / nights, 2) if nights else 0,
        "revpar": round(revenue / available, 2) if available else 0,
        "stay": round(sum((r.check_out - r.check_in).days for r in sold) / len(sold), 1) if sold else 0,
        "cancelled": sum(r.status == "cancelled" for r in stays),
        "no_show": sum(r.status == "no_show" for r in stays),
        "expenses": sum(r["net"] for r in rows if r["account__kind"] == "expense")})