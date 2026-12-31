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

    @property
    def can_serve(self):
        return self.has_role("Manager", "Waiter")

    @property
    def can_cook(self):
        return self.has_role("Manager", "Chef")

    @property
    def can_store(self):
        return self.has_role("Manager", "Storekeeper")

    @property
    def can_buy(self):
        return self.has_role("Manager", "Storekeeper", "Procurement", "Chef")

    @property
    def can_services(self):
        return self.has_role("Manager", "Receptionist", "Laundry")

    @property
    def can_work(self):
        return self.is_superuser or self.groups.exists()

    @property
    def can_finance(self):
        return self.has_role("Manager", "Accountant")

    @property
    def can_report(self):
        return self.has_role("Manager", "Accountant", "Owner")

    @property
    def unread(self):
        return self.notification_set.filter(read=False).count()


class AuditLog(models.Model):
    actor = models.ForeignKey(User, on_delete=models.PROTECT)
    action = models.CharField(max_length=50)
    target = models.CharField(max_length=100)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.actor} {self.action}: {self.target}"


def record(request, action, target):
    AuditLog.objects.create(actor=request.user, action=action, target=str(target)[:100])
class LoginFailure(models.Model):
    username = models.CharField(max_length=150, db_index=True)
    created_at = models.DateTimeField(auto_now_add=True)