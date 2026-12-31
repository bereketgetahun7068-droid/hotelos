from datetime import timedelta

from django.contrib.auth.backends import ModelBackend
from django.utils import timezone

from .models import LoginFailure


class LimitedBackend(ModelBackend):
    """Blocks a username for 15 minutes after 5 wrong passwords."""

    def authenticate(self, request, username=None, password=None, **kwargs):
        if not username or password is None:
            return None
        username = username[:150]
        since = timezone.now() - timedelta(minutes=15)
        failures = LoginFailure.objects.filter(username__iexact=username)
        if failures.filter(created_at__gte=since).count() >= 5:
            return None
        user = super().authenticate(request, username=username, password=password, **kwargs)
        if user:
            failures.delete()
        else:
            LoginFailure.objects.create(username=username)
        return user