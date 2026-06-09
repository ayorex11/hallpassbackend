from django.db import transaction
from drf_yasg.utils import swagger_auto_schema
from rest_framework import status
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.permissions import IsAdminUser, IsStudent
from bookings.models import (
    Booking,
    BookingArchive,
    HoldSession,
    HoldSessionStatus,
    HoldMembership,
    Payment,
    PaymentStatus,
    SemesterReset,
)
from bookings.serializers import (
    BookingArchiveSerializer,
    SemesterResetSerializer,
    SemesterResetTriggerSerializer,
)
from hostels.models import Bed, BedStatus, Room


class SemesterResetView(APIView):
    permission_classes = [IsAdminUser]

    @swagger_auto_schema(
        tags=['admin'],
        operation_summary='Trigger semester reset',
        request_body=SemesterResetTriggerSerializer,
    )
    def post(self, request):
        serializer = SemesterResetTriggerSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        semester_label = serializer.validated_data['semester_label']

        if SemesterReset.objects.filter(semester_label=semester_label).exists():
            return Response(
                {'error': 'A reset for this semester label has already been performed. Use a different label.'},
                status=status.HTTP_400_BAD_REQUEST,
            )

        try:
            with transaction.atomic():
                bookings = Booking.objects.filter(
                    payment__status=PaymentStatus.SUCCESS,
                ).select_related(
                    'student', 'hostel', 'room', 'room__floor', 'bed', 'payment',
                )

                archived_count = 0
                for booking in bookings:
                    receipt_url = ''
                    if booking.receipt_qr:
                        receipt_url = request.build_absolute_uri(booking.receipt_qr.url)

                    BookingArchive.objects.create(
                        original_booking_id=booking.id,
                        student=booking.student,
                        hostel_name=booking.hostel.name,
                        floor_label=booking.room.floor.label,
                        room_number=booking.room.room_number,
                        bed_label=booking.bed.bed_label,
                        booking_reference=booking.booking_reference,
                        amount_paid=booking.payment.amount,
                        semester_label=semester_label,
                        receipt_qr_url=receipt_url,
                    )
                    archived_count += 1

                HoldSession.objects.filter(status=HoldSessionStatus.ACTIVE).update(
                    status=HoldSessionStatus.CANCELLED,
                )

                Bed.objects.filter(status=BedStatus.HELD).update(
                    status=BedStatus.AVAILABLE,
                    occupant=None,
                )

                Booking.objects.all().delete()
                HoldMembership.objects.all().delete()
                HoldSession.objects.all().delete()

                beds_reset = Bed.objects.update(status=BedStatus.AVAILABLE, occupant=None)
                for room in Room.objects.all():
                    room.refresh_status()

                reset_record = SemesterReset.objects.create(
                    semester_label=semester_label,
                    triggered_by=request.user,
                    bookings_archived=archived_count,
                    beds_reset=beds_reset,
                )

        except Exception:
            return Response(
                {'error': 'Semester reset failed. No changes were saved.'},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR,
            )

        message = (
            f'Semester reset complete. {archived_count} bookings archived. '
            f'{beds_reset} beds are now available.'
        )
        if archived_count == 0:
            message = (
                f'Semester reset complete. No bookings were archived. '
                f'{beds_reset} beds are now available.'
            )

        return Response(
            {
                'data': {
                    'semester_label': reset_record.semester_label,
                    'bookings_archived': reset_record.bookings_archived,
                    'beds_reset': reset_record.beds_reset,
                    'triggered_at': reset_record.triggered_at,
                },
                'message': message,
            },
            status=status.HTTP_200_OK,
        )


class SemesterResetListView(APIView):
    permission_classes = [IsAdminUser]

    @swagger_auto_schema(
        tags=['admin'],
        operation_summary='List past semester resets',
    )
    def get(self, request):
        resets = SemesterReset.objects.select_related('triggered_by').all()
        return Response(
            {
                'data': SemesterResetSerializer(resets, many=True).data,
                'message': 'Semester resets retrieved successfully.',
            },
            status=status.HTTP_200_OK,
        )


class BookingArchiveListView(APIView):
    permission_classes = [IsAdminUser]

    @swagger_auto_schema(
        tags=['admin'],
        operation_summary='List archived bookings',
    )
    def get(self, request):
        qs = BookingArchive.objects.select_related('student', 'student__student_profile').all()

        semester_label = request.query_params.get('semester_label')
        if semester_label:
            qs = qs.filter(semester_label=semester_label)

        search = request.query_params.get('search', '').strip()
        if search:
            qs = qs.filter(
                student__full_name__icontains=search,
            ) | qs.filter(
                student__student_profile__matric_number__icontains=search,
            )

        page = max(1, int(request.query_params.get('page', 1)))
        page_size = 20
        total = qs.count()
        start = (page - 1) * page_size
        records = qs[start:start + page_size]

        return Response(
            {
                'data': {
                    'results': BookingArchiveSerializer(records, many=True).data,
                    'count': total,
                    'page': page,
                    'page_size': page_size,
                    'total_pages': max(1, (total + page_size - 1) // page_size),
                },
                'message': 'Archived bookings retrieved successfully.',
            },
            status=status.HTTP_200_OK,
        )


class MyBookingHistoryView(APIView):
    permission_classes = [IsStudent]

    @swagger_auto_schema(
        tags=['bookings'],
        operation_summary='List my archived booking history',
    )
    def get(self, request):
        archives = BookingArchive.objects.filter(student=request.user).order_by('-archived_at')
        return Response(
            {
                'data': BookingArchiveSerializer(archives, many=True).data,
                'message': 'Booking history retrieved successfully.',
            },
            status=status.HTTP_200_OK,
        )
