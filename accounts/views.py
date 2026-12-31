from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.shortcuts import render


@login_required(login_url="staff_login")
def staff_home(request):
    if not request.user.can_work:
        raise PermissionDenied
    return render(request, "staff_home.html")