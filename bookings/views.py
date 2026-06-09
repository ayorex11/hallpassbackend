import json

from django.db import transaction
from django.utils import timezone
from drf_yasg import openapi
from drf_yasg.utils import swagger_auto_schema
from rest_framework import status
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.permissions import IsStudent
from bookings.models import (
    Booking,
    HoldMembership,
    HoldSession,
    HoldSessionStatus,
    Payment,
    PaymentStatus,
)
from bookings.serializers import (
    BookingSerializer,
    GroupCreateHoldSerializer,
    GroupInitiatePaymentSerializer,
    GroupJoinHoldSerializer,
    HoldSessionStatusSerializer,
    SoloInitiateSerializer,
)
from bookings.utils import (
    check_and_expire_hold,
    create_payment_for_membership,
    expire_hold_session,
    process_successful_payment,
    student_has_active_hold,
    student_has_confirmed_booking,
    verify_paystack_signature,
)
from hostels.models import Bed, BedStatus, Room
from hostels.serializers import RoomSerializer


class SoloInitiateView(APIView):
    permission_classes = [IsStudent]

    @swagger_auto_schema(
        tags=['bookings'],
        operation_summary='Initiate solo booking',
        request_body=SoloInitiateSerializer,
        responses={200: 'Hold and Paystack URL', 400: 'Error'},
    )
    def post(self, request):
        serializer = SoloInitiateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        room_id = serializer.validated_data['room_id']
        student = request.user

        if student_has_active_hold(student):
            return Response(
                {'error': 'You already have an active hold session.'},
                status=status.HTTP_400_BAD_REQUEST,
            )

        try:
            with transaction.atomic():
                room = Room.objects.select_for_update().get(pk=room_id)
                hostel = room.floor.hostel

                if student_has_confirmed_booking(student):
                    return Response(
                        {'error': 'You already have a room booking. View it under My Bookings.'},
                        status=status.HTTP_400_BAD_REQUEST,
                    )

                bed = (
                    Bed.objects.select_for_update()
                    .filter(room=room, status=BedStatus.AVAILABLE)
                    .order_by('id')
                    .first()
                )
                if not bed:
                    return Response(
                        {'error': 'No available beds in this room.'},
                        status=status.HTTP_400_BAD_REQUEST,
                    )

                bed.status = BedStatus.HELD
                bed.occupant = student
                bed.save(update_fields=['status', 'occupant', 'updated_at'])

                hold = HoldSession.objects.create(
                    room=room,
                    organizer=student,
                    max_occupants=1,
                )
                membership = HoldMembership.objects.create(
                    hold_session=hold,
                    student=student,
                    bed=bed,
                )

                payment, auth_url = create_payment_for_membership(membership)

        except Room.DoesNotExist:
            return Response({'error': 'Room not found.'}, status=status.HTTP_404_NOT_FOUND)
        except ValueError as exc:
            return Response({'error': str(exc)}, status=status.HTTP_400_BAD_REQUEST)

        return Response(
            {
                'data': {
                    'hold_code': hold.hold_code,
                    'paystack_authorization_url': auth_url,
                    'paystack_reference': payment.paystack_reference,
                    'expires_at': hold.expires_at,
                },
                'message': 'Solo booking initiated. Complete payment within 30 minutes.',
            },
            status=status.HTTP_200_OK,
        )


class GroupCreateHoldView(APIView):
    permission_classes = [IsStudent]

    @swagger_auto_schema(
        tags=['bookings'],
        operation_summary='Create group hold',
        request_body=GroupCreateHoldSerializer,
    )
    def post(self, request):
        serializer = GroupCreateHoldSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        room_id = serializer.validated_data['room_id']
        group_size = serializer.validated_data['group_size']
        student = request.user

        if student_has_active_hold(student):
            return Response(
                {'error': 'You already have an active hold session.'},
                status=status.HTTP_400_BAD_REQUEST,
            )

        if student_has_confirmed_booking(student):
            return Response(
                {'error': 'You already have a room booking. View it under My Bookings.'},
                status=status.HTTP_400_BAD_REQUEST,
            )

        try:
            with transaction.atomic():
                room = Room.objects.select_for_update().get(pk=room_id)

                if group_size > room.total_beds:
                    return Response(
                        {'error': f'Group size cannot exceed {room.total_beds} beds.'},
                        status=status.HTTP_400_BAD_REQUEST,
                    )

                beds = list(
                    Bed.objects.select_for_update()
                    .filter(room=room)
                    .order_by('id')
                )
                available = [b for b in beds if b.status == BedStatus.AVAILABLE]
                if len(available) < group_size:
                    return Response(
                        {'error': 'Not enough available beds for this group size.'},
                        status=status.HTTP_400_BAD_REQUEST,
                    )

                for bed in beds:
                    if bed.status == BedStatus.AVAILABLE:
                        bed.status = BedStatus.HELD
                        bed.save(update_fields=['status', 'updated_at'])

                organizer_bed = available[0]
                organizer_bed.occupant = student
                organizer_bed.save(update_fields=['occupant', 'updated_at'])

                hold = HoldSession.objects.create(
                    room=room,
                    organizer=student,
                    max_occupants=group_size,
                )
                HoldMembership.objects.create(
                    hold_session=hold,
                    student=student,
                    bed=organizer_bed,
                )

        except Room.DoesNotExist:
            return Response({'error': 'Room not found.'}, status=status.HTTP_404_NOT_FOUND)

        room.refresh_from_db()
        return Response(
            {
                'data': {
                    'hold_code': hold.hold_code,
                    'expires_at': hold.expires_at,
                    'room_detail': RoomSerializer(room).data,
                },
                'message': 'Group hold created. Share the hold code with your group.',
            },
            status=status.HTTP_201_CREATED,
        )


class GroupJoinHoldView(APIView):
    permission_classes = [IsStudent]

    @swagger_auto_schema(
        tags=['bookings'],
        operation_summary='Join group hold',
        request_body=GroupJoinHoldSerializer,
    )
    def post(self, request):
        serializer = GroupJoinHoldSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        hold_code = serializer.validated_data['hold_code'].upper()
        student = request.user

        hold = HoldSession.objects.filter(hold_code=hold_code).first()
        if not hold:
            return Response({'error': 'Hold session not found.'}, status=status.HTTP_404_NOT_FOUND)

        hold = check_and_expire_hold(hold)
        if hold.status != HoldSessionStatus.ACTIVE:
            return Response({'error': 'This hold session is no longer active.'}, status=status.HTTP_400_BAD_REQUEST)

        if HoldMembership.objects.filter(hold_session=hold, student=student).exists():
            return Response({'error': 'You are already in this hold session.'}, status=status.HTTP_400_BAD_REQUEST)

        if student_has_active_hold(student, exclude_hold=hold):
            return Response(
                {'error': 'You already have an active hold session.'},
                status=status.HTTP_400_BAD_REQUEST,
            )

        if student_has_confirmed_booking(student):
            return Response(
                {'error': 'You already have a room booking. View it under My Bookings.'},
                status=status.HTTP_400_BAD_REQUEST,
            )

        if hold.member_count() >= hold.max_occupants:
            return Response({'error': 'This hold session is at full capacity.'}, status=status.HTTP_400_BAD_REQUEST)

        with transaction.atomic():
            hold = HoldSession.objects.select_for_update().get(pk=hold.pk)
            bed = (
                Bed.objects.select_for_update()
                .filter(room=hold.room, status=BedStatus.HELD, occupant__isnull=True)
                .order_by('id')
                .first()
            )
            if not bed:
                return Response(
                    {'error': 'No available held beds in this room.'},
                    status=status.HTTP_400_BAD_REQUEST,
                )

            bed.occupant = student
            bed.save(update_fields=['occupant', 'updated_at'])
            HoldMembership.objects.create(
                hold_session=hold,
                student=student,
                bed=bed,
            )

        return Response(
            {
                'data': HoldSessionStatusSerializer(hold, context={'request': request}).data,
                'message': 'Successfully joined the hold session.',
            },
            status=status.HTTP_200_OK,
        )


class GroupInitiatePaymentView(APIView):
    permission_classes = [IsStudent]

    @swagger_auto_schema(
        tags=['bookings'],
        operation_summary='Initiate group member payment',
        request_body=GroupInitiatePaymentSerializer,
    )
    def post(self, request):
        serializer = GroupInitiatePaymentSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        hold_code = serializer.validated_data['hold_code'].upper()
        student = request.user

        hold = HoldSession.objects.filter(hold_code=hold_code).first()
        if not hold:
            return Response({'error': 'Hold session not found.'}, status=status.HTTP_404_NOT_FOUND)

        hold = check_and_expire_hold(hold)
        if hold.status != HoldSessionStatus.ACTIVE:
            return Response({'error': 'This hold session is no longer active.'}, status=status.HTTP_400_BAD_REQUEST)

        membership = HoldMembership.objects.filter(hold_session=hold, student=student).first()
        if not membership:
            return Response({'error': 'You are not a member of this hold session.'}, status=status.HTTP_400_BAD_REQUEST)

        if membership.has_paid:
            return Response({'error': 'You have already paid for this hold.'}, status=status.HTTP_400_BAD_REQUEST)

        if hasattr(membership, 'payment') and membership.payment.status == PaymentStatus.PENDING:
            return Response(
                {'error': 'Payment already initiated. Use the existing authorization URL.'},
                status=status.HTTP_400_BAD_REQUEST,
            )

        try:
            payment, auth_url = create_payment_for_membership(membership)
        except ValueError as exc:
            return Response({'error': str(exc)}, status=status.HTTP_400_BAD_REQUEST)

        return Response(
            {
                'data': {
                    'hold_code': hold.hold_code,
                    'paystack_authorization_url': auth_url,
                    'paystack_reference': payment.paystack_reference,
                    'expires_at': hold.expires_at,
                },
                'message': 'Payment initiated. Complete payment on Paystack.',
            },
            status=status.HTTP_200_OK,
        )


class PaystackWebhookView(APIView):
    permission_classes = [AllowAny]
    authentication_classes = []

    @swagger_auto_schema(
        tags=['bookings'],
        operation_summary='Paystack webhook',
        operation_description='Public endpoint for Paystack charge.success events.',
        security=[],
    )
    def post(self, request):
        signature = request.META.get('HTTP_X_PAYSTACK_SIGNATURE', '')
        raw_body = request.body

        if not verify_paystack_signature(raw_body, signature):
            return Response({'error': 'Invalid signature.'}, status=status.HTTP_400_BAD_REQUEST)

        try:
            payload = json.loads(raw_body)
        except json.JSONDecodeError:
            return Response({'error': 'Invalid JSON payload.'}, status=status.HTTP_400_BAD_REQUEST)

        event = payload.get('event')
        if event != 'charge.success':
            return Response({'message': 'Event ignored.'}, status=status.HTTP_200_OK)

        reference = payload.get('data', {}).get('reference')
        if not reference:
            return Response({'error': 'Missing payment reference.'}, status=status.HTTP_400_BAD_REQUEST)

        payment = Payment.objects.filter(paystack_reference=reference).first()
        if not payment:
            return Response({'error': 'Payment not found.'}, status=status.HTTP_404_NOT_FOUND)

        process_successful_payment(payment)
        return Response({'message': 'Webhook processed successfully.'}, status=status.HTTP_200_OK)


class MyBookingsListView(APIView):
    permission_classes = [IsStudent]

    @swagger_auto_schema(tags=['bookings'], operation_summary='List my bookings')
    def get(self, request):
        bookings = Booking.objects.filter(student=request.user).select_related(
            'hostel', 'room', 'bed', 'student__student_profile',
        )
        return Response(
            {
                'data': BookingSerializer(bookings, many=True, context={'request': request}).data,
                'message': 'Bookings retrieved successfully.',
            },
            status=status.HTTP_200_OK,
        )


class MyBookingDetailView(APIView):
    permission_classes = [IsStudent]

    @swagger_auto_schema(tags=['bookings'], operation_summary='Booking detail with QR receipt')
    def get(self, request, booking_reference):
        booking = Booking.objects.filter(
            student=request.user,
            booking_reference=booking_reference,
        ).select_related('hostel', 'room', 'bed', 'student__student_profile').first()

        if not booking:
            return Response({'error': 'Booking not found.'}, status=status.HTTP_404_NOT_FOUND)

        return Response(
            {
                'data': BookingSerializer(booking, context={'request': request}).data,
                'message': 'Booking retrieved successfully.',
            },
            status=status.HTTP_200_OK,
        )


class HoldStatusView(APIView):
    permission_classes = [IsStudent]

    @swagger_auto_schema(tags=['bookings'], operation_summary='Hold session status')
    def get(self, request, hold_code):
        hold = HoldSession.objects.filter(hold_code=hold_code.upper()).prefetch_related(
            'memberships__student',
            'memberships__bed',
            'memberships__payment',
            'room__beds',
            'room__floor__hostel',
        ).first()

        if not hold:
            return Response({'error': 'Hold session not found.'}, status=status.HTTP_404_NOT_FOUND)

        hold = check_and_expire_hold(hold)

        is_member = hold.memberships.filter(student=request.user).exists()
        is_organizer = hold.organizer_id == request.user.id
        if not is_member and not is_organizer:
            return Response({'error': 'You are not part of this hold session.'}, status=status.HTTP_403_FORBIDDEN)

        return Response(
            {
                'data': HoldSessionStatusSerializer(hold, context={'request': request}).data,
                'message': 'Hold status retrieved successfully.',
            },
            status=status.HTTP_200_OK,
        )
