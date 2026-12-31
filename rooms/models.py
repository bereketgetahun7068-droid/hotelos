from django.core.exceptions import ValidationError
from django.db import models


class Hotel(models.Model):
    name = models.CharField(max_length=100)
    city = models.CharField(max_length=100)

    def __str__(self):
        return self.name


class Branch(models.Model):
    hotel = models.ForeignKey(Hotel, on_delete=models.PROTECT)
    name = models.CharField(max_length=100)

    class Meta:
        verbose_name_plural = "branches"

    def __str__(self):
        return f"{self.hotel} - {self.name}"


class Amenity(models.Model):
    name = models.CharField(max_length=50, unique=True)

    class Meta:
        verbose_name_plural = "amenities"

    def __str__(self):
        return self.name


class RoomType(models.Model):
    name = models.CharField(max_length=50)
    capacity = models.PositiveIntegerField(default=2)
    price = models.DecimalField(max_digits=10, decimal_places=2)  # ETB per night
    photo = models.CharField(max_length=100, blank=True,
                             help_text="File name in static/images/rooms")
    description = models.TextField(blank=True)
    bed_type = models.CharField(max_length=50, blank=True)

    @property
    def src(self):
        from django.templatetags.static import static
        if not self.photo or self.photo.startswith("http"):
            return self.photo
        return static(f"images/{self.photo}")

    def __str__(self):
        return self.name


class Room(models.Model):
    STATUS = [
        ("available", "Available"),
        ("occupied", "Occupied"),
        ("maintenance", "Maintenance"),
    ]
    CLEANING = [("clean", "Clean"), ("dirty", "Dirty")]

    hotel = models.ForeignKey(Hotel, on_delete=models.PROTECT)
    branch = models.ForeignKey(Branch, on_delete=models.PROTECT, null=True, blank=True)
    room_type = models.ForeignKey(RoomType, on_delete=models.PROTECT)
    number = models.CharField(max_length=10)
    floor = models.PositiveIntegerField(default=1)
    accessible = models.BooleanField("wheelchair accessible", default=False)
    amenities = models.ManyToManyField(Amenity, blank=True)
    status = models.CharField(max_length=20, choices=STATUS, default="available")
    cleaning = models.CharField(max_length=10, choices=CLEANING, default="clean")

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["hotel", "number"], name="unique_room_per_hotel")
        ]

    def save(self, *args, **kwargs):
        old = Room.objects.filter(pk=self.pk).values("status", "cleaning").first()
        super().save(*args, **kwargs)
        new = {"status": self.status, "cleaning": self.cleaning}
        if old != new:
            RoomHistory.objects.create(room=self, **new)

    def __str__(self):
        return f"Room {self.number}"


class RoomHistory(models.Model):
    room = models.ForeignKey(Room, on_delete=models.CASCADE)
    status = models.CharField(max_length=20, choices=Room.STATUS)
    cleaning = models.CharField(max_length=10, choices=Room.CLEANING)
    changed_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name_plural = "room history"


class RoomBlock(models.Model):
    room = models.ForeignKey(Room, on_delete=models.CASCADE)
    start = models.DateField()
    end = models.DateField(help_text="The room is free again on this date.")
    reason = models.CharField(max_length=100)

    def clean(self):
        if not (self.room_id and self.start and self.end):
            return
        if self.end <= self.start:
            raise ValidationError("End must be after start.")
        if self.room.reservation_set.filter(
                status__in=["confirmed", "checked_in"],
                check_in__lt=self.end, check_out__gt=self.start).exists():
            raise ValidationError("This room has a booking in those dates.")

    def __str__(self):
        return f"{self.room}: {self.reason}"