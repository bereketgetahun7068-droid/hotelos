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


class ContactMessage(models.Model):
    name = models.CharField(max_length=80)
    contact = models.CharField("phone or email", max_length=100)
    message = models.TextField(max_length=1000)
    answered = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)
class TableRequest(models.Model):
    name = models.CharField(max_length=80)
    email = models.EmailField(blank=True)
    phone = models.CharField(max_length=20)
    date = models.DateField()
    time = models.TimeField()
    guests = models.PositiveSmallIntegerField()
    requests = models.CharField(max_length=300, blank=True)


class Subscriber(models.Model):
    email = models.EmailField(unique=True)
class Content(models.Model):
    SECTIONS = [(s, s.title()) for s in
                ["hero", "offer", "facility", "gallery", "food", "faq"]]
    section = models.CharField(max_length=10, choices=SECTIONS)
    title = models.CharField(max_length=120)
    text = models.TextField(blank=True)
    label = models.CharField("price, dates or gallery category", max_length=80, blank=True)
    image = models.CharField("photo file name or link", max_length=500, blank=True)
    order = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ["order", "pk"]

    @property
    def src(self):
        from django.templatetags.static import static
        if not self.image or self.image.startswith("http"):
            return self.image
        return static(f"images/{self.image}")

    def __str__(self):
        return f"{self.section}: {self.title}"