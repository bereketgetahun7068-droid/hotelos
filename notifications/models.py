from django.conf import settings
from django.core.mail import send_mail
from django.db import models


class Notification(models.Model):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    message = models.CharField(max_length=200)
    read = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)


class EmailLog(models.Model):
    to = models.EmailField()
    subject = models.CharField(max_length=150)
    body = models.TextField()
    sent = models.BooleanField(default=False)
    attempts = models.PositiveIntegerField(default=0)
    error = models.CharField(max_length=200, blank=True)

    def deliver(self):
        self.attempts += 1
        try:
            send_mail(self.subject, self.body, None, [self.to])
            self.sent, self.error = True, ""
        except Exception as problem:
            self.error = str(problem)[:200]
        self.save()