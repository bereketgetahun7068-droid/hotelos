from django.db import models


class Hotel(models.Model):
    name = models.CharField(max_length=100)
    city = models.CharField(max_length=100)

    def __str__(self):
        return self.name


class RoomType(models.Model):
    name = models.CharField(max_length=50)
    capacity = models.PositiveIntegerField(default=2)
    price = models.DecimalField(max_digits=10, decimal_places=2)  # ETB per night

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
    room_type = models.ForeignKey(RoomType, on_delete=models.PROTECT)
    number = models.CharField(max_length=10)
    status = models.CharField(max_length=20, choices=STATUS, default="available")
    cleaning = models.CharField(max_length=10, choices=CLEANING, default="clean")

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["hotel", "number"], name="unique_room_per_hotel")
        ]

    def __str__(self):
        return f"Room {self.number}"