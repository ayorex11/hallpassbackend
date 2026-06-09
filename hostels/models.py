from django.conf import settings
from django.db import models


class Gender(models.TextChoices):
    MALE = 'male', 'Male'
    FEMALE = 'female', 'Female'
    MIXED = 'mixed', 'Mixed'


class Hostel(models.Model):
    name = models.CharField(max_length=255)
    gender = models.CharField(max_length=10, choices=Gender.choices)
    description = models.TextField(blank=True)
    price_per_bed = models.DecimalField(max_digits=12, decimal_places=2)
    image = models.ImageField(upload_to='hostels/', blank=True, null=True)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['name']

    def __str__(self):
        return self.name


class Floor(models.Model):
    hostel = models.ForeignKey(Hostel, on_delete=models.CASCADE, related_name='floors')
    floor_number = models.IntegerField()
    label = models.CharField(max_length=100)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['hostel', 'floor_number']
        unique_together = [['hostel', 'floor_number']]

    def __str__(self):
        return f'{self.hostel.name} — {self.label}'


class RoomStatus(models.TextChoices):
    AVAILABLE = 'available', 'Available'
    PARTIALLY_BOOKED = 'partially_booked', 'Partially Booked'
    FULLY_BOOKED = 'fully_booked', 'Fully Booked'


class Room(models.Model):
    floor = models.ForeignKey(Floor, on_delete=models.CASCADE, related_name='rooms')
    room_number = models.CharField(max_length=20)
    image = models.ImageField(upload_to='rooms/', blank=True, null=True)
    total_beds = models.IntegerField()
    status = models.CharField(
        max_length=20,
        choices=RoomStatus.choices,
        default=RoomStatus.AVAILABLE,
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['floor', 'room_number']
        unique_together = [['floor', 'room_number']]

    def __str__(self):
        return f'{self.floor.hostel.name} — Room {self.room_number}'

    @property
    def hostel(self):
        return self.floor.hostel

    def compute_status(self):
        beds = self.beds.all()
        if not beds.exists():
            return RoomStatus.AVAILABLE
        statuses = list(beds.values_list('status', flat=True))
        booked_or_held = sum(1 for s in statuses if s in ('held', 'booked'))
        if booked_or_held == 0:
            return RoomStatus.AVAILABLE
        if all(s == 'booked' for s in statuses):
            return RoomStatus.FULLY_BOOKED
        return RoomStatus.PARTIALLY_BOOKED

    def refresh_status(self):
        new_status = self.compute_status()
        if self.status != new_status:
            Room.objects.filter(pk=self.pk).update(status=new_status)
            self.status = new_status


class BedStatus(models.TextChoices):
    AVAILABLE = 'available', 'Available'
    HELD = 'held', 'Held'
    BOOKED = 'booked', 'Booked'


class Bed(models.Model):
    room = models.ForeignKey(Room, on_delete=models.CASCADE, related_name='beds')
    bed_label = models.CharField(max_length=50)
    status = models.CharField(
        max_length=20,
        choices=BedStatus.choices,
        default=BedStatus.AVAILABLE,
    )
    occupant = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='occupied_beds',
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['room', 'bed_label']
        unique_together = [['room', 'bed_label']]

    def __str__(self):
        return f'{self.room} — {self.bed_label} ({self.status})'
