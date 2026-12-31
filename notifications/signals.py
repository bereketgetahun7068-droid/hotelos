from django.db import transaction
from django.db.models import Q
from django.db.models.signals import post_save, pre_save
from django.dispatch import receiver

from accounts.models import User
from housekeeping.models import Task
from maintenance.models import Job
from reservations.models import Reservation
from .models import EmailLog, Notification


def notify(role, message):
    users = User.objects.filter(Q(is_superuser=True) | Q(groups__name=role),
                                is_active=True).distinct()
    Notification.objects.bulk_create(
        [Notification(user=u, message=message[:200]) for u in users])


def email(booking, subject):
    guest = booking.guest
    if guest.email and guest.contact_preference != "none":
        log = EmailLog.objects.create(
            to=guest.email, subject=f"{subject}: {booking.reference}",
            body=f"Dear {guest.full_name},\n{subject}.\nRoom: {booking.room}\n"
                 f"{booking.check_in} to {booking.check_out}")
        transaction.on_commit(log.deliver)


@receiver(pre_save, sender=Reservation)
@receiver(pre_save, sender=Task)
def remember(sender, instance, **kwargs):
    instance._old = sender.objects.filter(pk=instance.pk).values_list("status", flat=True).first()


@receiver(post_save, sender=Reservation)
def booking_changed(sender, instance, created, **kwargs):
    if created:
        notify("Receptionist", f"New booking {instance.reference}")
        email(instance, "Booking confirmed")
    elif instance._old != instance.status and instance.status == "cancelled":
        email(instance, "Booking cancelled")


@receiver(post_save, sender=Task)
def room_ready(sender, instance, **kwargs):
    if instance._old != instance.status and instance.status == "inspected":
        notify("Receptionist", f"{instance.room} is ready")


@receiver(post_save, sender=Job)
def new_job(sender, instance, created, **kwargs):
    if created:
        notify("Maintenance", f"New job: {instance.description}")