import hashlib
import hmac
import json
import secrets
import string

import qrcode
import requests
from django.conf import settings
from django.core.files.base import ContentFile
from django.db import transaction
from django.utils import timezone

from bookings.models import (
    Booking,
    HoldMembership,
    HoldSession,
    HoldSessionStatus,
    Payment,
    PaymentStatus,
)
from hostels.models import Bed, BedStatus


def generate_paystack_reference():
    alphabet = string.ascii_lowercase + string.digits
    return 'HP' + ''.join(secrets.choice(alphabet) for _ in range(20))


def expire_hold_session(hold_session):
    """Expire a hold — settle paid members' bookings and release unpaid beds."""
    if hold_session.status != HoldSessionStatus.ACTIVE:
        return hold_session

    with transaction.atomic():
        hold_session = HoldSession.objects.select_for_update().get(pk=hold_session.pk)
        if hold_session.status != HoldSessionStatus.ACTIVE:
            return hold_session

        memberships = list(
            hold_session.memberships.select_related('bed', 'student', 'payment')
        )
        paid_members = [m for m in memberships if m.has_paid]
        unpaid_members = [m for m in memberships if not m.has_paid]

        for membership in paid_members:
            if hasattr(membership, 'payment') and membership.payment.status == PaymentStatus.SUCCESS:
                if not Booking.objects.filter(payment=membership.payment).exists():
                    create_booking_from_membership(membership)

        for membership in unpaid_members:
            bed = membership.bed
            if hasattr(membership, 'payment') and membership.payment.status == PaymentStatus.PENDING:
                membership.payment.status = PaymentStatus.FAILED
                membership.payment.save(update_fields=['status', 'updated_at'])
            if bed.status == BedStatus.HELD:
                bed.status = BedStatus.AVAILABLE
                bed.occupant = None
                bed.save(update_fields=['status', 'occupant', 'updated_at'])
            membership.delete()

        _release_remaining_held_beds(hold_session)

        if paid_members:
            hold_session.status = HoldSessionStatus.PARTIALLY_PAID
        else:
            hold_session.status = HoldSessionStatus.EXPIRED
        hold_session.save(update_fields=['status', 'updated_at'])

    hold_session.room.refresh_status()
    return hold_session


def check_and_expire_hold(hold_session):
    """Lazy expiry check when reading a hold session."""
    if hold_session.status == HoldSessionStatus.ACTIVE and hold_session.is_expired:
        return expire_hold_session(hold_session)
    return hold_session


def expire_all_expired_holds():
    """
    Expire any holds that have passed their expires_at timestamp.
    This helps bed availability update even if a client stops polling.
    """
    expired_holds = HoldSession.objects.filter(
        status=HoldSessionStatus.ACTIVE,
        expires_at__lte=timezone.now(),
    )
    for hold in expired_holds:
        expire_hold_session(hold)


def student_has_active_hold(student, exclude_hold=None):
    qs = HoldSession.objects.filter(
        status=HoldSessionStatus.ACTIVE,
        memberships__student=student,
    )
    if exclude_hold:
        qs = qs.exclude(pk=exclude_hold.pk)
    for hold in qs.distinct():
        hold = check_and_expire_hold(hold)
        if hold.status == HoldSessionStatus.ACTIVE:
            return True
    return False


def student_has_confirmed_booking(student):
    """One active booking per student (any hostel)."""
    return Booking.objects.filter(student=student).exists()


def initialize_paystack_transaction(email, amount_naira, reference, callback_url=None):
    url = 'https://api.paystack.co/transaction/initialize'
    headers = {
        'Authorization': f'Bearer {settings.PAYSTACK_SECRET_KEY}',
        'Content-Type': 'application/json',
    }
    amount_kobo = int(amount_naira * 100)
    payload = {
        'email': email,
        'amount': amount_kobo,
        'reference': reference,
        'callback_url': callback_url or settings.PAYSTACK_CALLBACK_URL,
    }
    response = requests.post(url, headers=headers, json=payload, timeout=30)
    data = response.json()
    if not response.ok or not data.get('status'):
        message = data.get('message', 'Paystack initialization failed')
        raise ValueError(message)
    return data['data']


def verify_paystack_signature(payload_bytes, signature):
    if not signature or not settings.PAYSTACK_SECRET_KEY:
        return False
    computed = hmac.new(
        settings.PAYSTACK_SECRET_KEY.encode('utf-8'),
        payload_bytes,
        hashlib.sha512,
    ).hexdigest()
    return hmac.compare_digest(computed, signature)


def generate_receipt_qr(booking):
    student = booking.student
    matric = ''
    if hasattr(student, 'student_profile'):
        matric = student.student_profile.matric_number

    payload = {
        'booking_reference': booking.booking_reference,
        'student_name': student.full_name,
        'matric_number': matric,
        'hostel': booking.hostel.name,
        'room': booking.room.room_number,
        'bed': booking.bed.bed_label,
    }
    qr_content = json.dumps(payload)
    qr = qrcode.QRCode(version=1, box_size=10, border=4)
    qr.add_data(qr_content)
    qr.make(fit=True)
    img = qr.make_image(fill_color='black', back_color='white')

    from io import BytesIO
    buffer = BytesIO()
    img.save(buffer, format='PNG')
    buffer.seek(0)
    filename = f'{booking.booking_reference}.png'
    booking.receipt_qr.save(filename, ContentFile(buffer.read()), save=True)
    return booking


def create_booking_from_membership(membership):
    """Create booking after successful payment for a membership."""
    if hasattr(membership, 'payment') and hasattr(membership.payment, 'booking'):
        return membership.payment.booking

    hold = membership.hold_session
    room = hold.room
    hostel = room.floor.hostel
    bed = membership.bed

    bed.status = BedStatus.BOOKED
    bed.occupant = membership.student
    bed.save(update_fields=['status', 'occupant', 'updated_at'])

    booking = Booking.objects.create(
        student=membership.student,
        bed=bed,
        hostel=hostel,
        room=room,
        payment=membership.payment,
    )
    generate_receipt_qr(booking)
    room.refresh_status()
    return booking


def process_successful_payment(payment):
    """Handle Paystack charge.success for a payment."""
    with transaction.atomic():
        payment = Payment.objects.select_for_update().get(pk=payment.pk)
        if payment.status == PaymentStatus.SUCCESS:
            return payment

        membership = payment.hold_membership
        hold = membership.hold_session
        hold = check_and_expire_hold(hold)

        if hold.status == HoldSessionStatus.EXPIRED:
            payment.status = PaymentStatus.FAILED
            payment.save(update_fields=['status', 'updated_at'])
            return payment

        payment.status = PaymentStatus.SUCCESS
        payment.confirmed_at = timezone.now()
        payment.save(update_fields=['status', 'confirmed_at', 'updated_at'])

        membership.has_paid = True
        membership.save(update_fields=['has_paid', 'updated_at'])

        if hold.max_occupants == 1:
            create_booking_from_membership(membership)
            hold.status = HoldSessionStatus.COMPLETED
            hold.save(update_fields=['status', 'updated_at'])
            _release_remaining_held_beds(hold)
        elif (
            hold.all_members_paid()
            and hold.member_count() >= hold.max_occupants
        ):
            for m in hold.memberships.select_related('payment', 'bed', 'student'):
                if m.has_paid and not Booking.objects.filter(payment=m.payment).exists():
                    create_booking_from_membership(m)
            hold.status = HoldSessionStatus.COMPLETED
            hold.save(update_fields=['status', 'updated_at'])
            _release_remaining_held_beds(hold)

    return payment


def _release_remaining_held_beds(hold):
    """Release held beds in the room that were not booked."""
    Bed.objects.filter(
        room=hold.room,
        status=BedStatus.HELD,
    ).update(status=BedStatus.AVAILABLE, occupant=None)
    hold.room.refresh_status()


def create_payment_for_membership(membership):
    """Initialize Paystack payment for a hold membership."""
    if hasattr(membership, 'payment'):
        payment = membership.payment
        if payment.status == PaymentStatus.SUCCESS:
            raise ValueError('Payment already completed for this membership.')
        if payment.status == PaymentStatus.PENDING:
            raise ValueError('Payment already initiated for this membership.')
    else:
        hostel = membership.hold_session.room.floor.hostel
        reference = generate_paystack_reference()
        payment = Payment.objects.create(
            hold_membership=membership,
            amount=hostel.price_per_bed,
            paystack_reference=reference,
        )

    paystack_data = initialize_paystack_transaction(
        email=membership.student.email,
        amount_naira=payment.amount,
        reference=payment.paystack_reference,
    )
    payment.paystack_access_code = paystack_data.get('access_code', '')
    payment.save(update_fields=['paystack_access_code', 'updated_at'])

    return payment, paystack_data.get('authorization_url')
