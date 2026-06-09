import secrets
import string
import uuid

from django.conf import settings
from django.db import models
from django.utils import timezone

from hostels.models import Bed, Hostel, Room


def generate_hold_code():
    alphabet = string.ascii_uppercase + string.digits
    while True:
        code = ''.join(secrets.choice(alphabet) for _ in range(8))
        if not HoldSession.objects.filter(hold_code=code).exists():
            return code


def generate_booking_reference():
    alphabet = string.ascii_uppercase + string.digits
    while True:
        suffix = ''.join(secrets.choice(alphabet) for _ in range(6))
        ref = f'HP-{suffix}'
        if not Booking.objects.filter(booking_reference=ref).exists():
            return ref


class HoldSessionStatus(models.TextChoices):
    ACTIVE = 'active', 'Active'
    EXPIRED = 'expired', 'Expired'
    PARTIALLY_PAID = 'partially_paid', 'Partially Paid'
    COMPLETED = 'completed', 'Completed'
    CANCELLED = 'cancelled', 'Cancelled'


class HoldSession(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    room = models.ForeignKey(Room, on_delete=models.CASCADE, related_name='hold_sessions')
    organizer = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='organized_holds',
    )
    hold_code = models.CharField(max_length=8, unique=True, blank=True)
    max_occupants = models.IntegerField()
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    expires_at = models.DateTimeField()
    status = models.CharField(
        max_length=20,
        choices=HoldSessionStatus.choices,
        default=HoldSessionStatus.ACTIVE,
    )

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return f'Hold {self.hold_code} — {self.room}'

    def save(self, *args, **kwargs):
        if not self.hold_code:
            self.hold_code = generate_hold_code()
        if not self.expires_at:
            from datetime import timedelta

            from django.conf import settings as django_settings
            minutes = getattr(django_settings, 'HOLD_EXPIRY_MINUTES', 30)
            self.expires_at = timezone.now() + timedelta(minutes=minutes)
        super().save(*args, **kwargs)

    @property
    def is_expired(self):
        return timezone.now() >= self.expires_at

    def all_members_paid(self):
        return not self.memberships.filter(has_paid=False).exists()

    def member_count(self):
        return self.memberships.count()


class HoldMembership(models.Model):
    hold_session = models.ForeignKey(
        HoldSession,
        on_delete=models.CASCADE,
        related_name='memberships',
    )
    student = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='hold_memberships',
    )
    bed = models.ForeignKey(Bed, on_delete=models.CASCADE, related_name='hold_memberships')
    joined_at = models.DateTimeField(auto_now_add=True)
    has_paid = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        unique_together = [['hold_session', 'student']]
        ordering = ['joined_at']

    def __str__(self):
        return f'{self.student.email} in hold {self.hold_session.hold_code}'


class PaymentStatus(models.TextChoices):
    PENDING = 'pending', 'Pending'
    SUCCESS = 'success', 'Success'
    FAILED = 'failed', 'Failed'


class Payment(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    hold_membership = models.OneToOneField(
        HoldMembership,
        on_delete=models.CASCADE,
        related_name='payment',
    )
    amount = models.DecimalField(max_digits=12, decimal_places=2)
    paystack_reference = models.CharField(max_length=100, unique=True)
    paystack_access_code = models.CharField(max_length=100, blank=True)
    status = models.CharField(
        max_length=20,
        choices=PaymentStatus.choices,
        default=PaymentStatus.PENDING,
    )
    initiated_at = models.DateTimeField(auto_now_add=True)
    confirmed_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-initiated_at']

    def __str__(self):
        return f'Payment {self.paystack_reference} — {self.status}'


class Booking(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    student = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='bookings',
    )
    bed = models.ForeignKey(Bed, on_delete=models.PROTECT, related_name='bookings')
    hostel = models.ForeignKey(Hostel, on_delete=models.PROTECT, related_name='bookings')
    room = models.ForeignKey(Room, on_delete=models.PROTECT, related_name='bookings')
    payment = models.OneToOneField(Payment, on_delete=models.PROTECT, related_name='booking')
    booking_reference = models.CharField(max_length=20, unique=True, blank=True)
    receipt_qr = models.ImageField(upload_to='receipts/', blank=True, null=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    is_verified = models.BooleanField(default=False)
    verified_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return f'{self.booking_reference} — {self.student.email}'

    def save(self, *args, **kwargs):
        if not self.booking_reference:
            self.booking_reference = generate_booking_reference()
        super().save(*args, **kwargs)


class BookingArchive(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    original_booking_id = models.UUIDField()
    student = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='archived_bookings',
    )
    hostel_name = models.CharField(max_length=255)
    floor_label = models.CharField(max_length=100)
    room_number = models.CharField(max_length=20)
    bed_label = models.CharField(max_length=50)
    booking_reference = models.CharField(max_length=20)
    amount_paid = models.DecimalField(max_digits=12, decimal_places=2)
    semester_label = models.CharField(max_length=50)
    archived_at = models.DateTimeField(auto_now_add=True)
    receipt_qr_url = models.CharField(max_length=500, blank=True)

    class Meta:
        ordering = ['-archived_at']

    def __str__(self):
        return f'{self.booking_reference} — {self.semester_label}'


class SemesterReset(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    semester_label = models.CharField(max_length=50)
    triggered_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
    )
    triggered_at = models.DateTimeField(auto_now_add=True)
    bookings_archived = models.IntegerField()
    beds_reset = models.IntegerField()

    class Meta:
        ordering = ['-triggered_at']

    def __str__(self):
        return f'Reset: {self.semester_label} ({self.triggered_at.date()})'
