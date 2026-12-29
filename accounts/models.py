from django.contrib.auth.models import AbstractUser
from django.db import models


class User(AbstractUser):
    role = models.CharField(max_length=30, default="guest")

    def has_role(self, *names):
        return self.is_superuser or self.groups.filter(name__in=names).exists()

    @property
    def can_desk(self):
        return self.has_role("Manager", "Receptionist")

    @property
    def can_clean(self):
        return self.has_role("Manager", "Housekeeper")

    @property
    def can_manage(self):
        return self.has_role("Manager")