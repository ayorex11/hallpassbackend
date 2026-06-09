from django.utils import timezone
from drf_yasg import openapi
from drf_yasg.utils import swagger_auto_schema
from rest_framework import status
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.permissions import IsPorter
from bookings.models import Booking, BookingArchive, PaymentStatus
from hostels.models import Bed, BedStatus, Room
from porter.serializers import PorterBookingSerializer, PorterVerifyScanSerializer



def get_porter_hostel(request):
    profile = getattr(request.user, 'porter_profile', None)
    if not profile or not profile.assigned_hostel:
        return None
    return profile.assigned_hostel


def get_porter_booking(request, booking_reference):
    hostel = get_porter_hostel(request)
    if not hostel:
        return None, Response(
            {'error': 'No hostel assigned to your porter account.'},
            status=status.HTTP_403_FORBIDDEN,
        )

    booking = Booking.objects.filter(
        booking_reference=booking_reference,
        hostel=hostel,
    ).select_related(
        'student', 'student__student_profile',
        'hostel', 'room', 'room__floor', 'bed',
    ).first()

    if not booking:
        return None, Response({'error': 'Booking not found.'}, status=status.HTTP_404_NOT_FOUND)

    return booking, None


class PorterVerifyReferenceView(APIView):
    permission_classes = [IsPorter]

    @swagger_auto_schema(
        tags=['porter'],
        operation_summary='Look up booking by reference',
    )
    def get(self, request, booking_reference):
        booking, error_response = get_porter_booking(request, booking_reference)
        if error_response:
            return error_response

        return Response(
            {
                'data': PorterBookingSerializer(booking, context={'request': request}).data,
                'message': 'Booking found.',
            },
            status=status.HTTP_200_OK,
        )


class PorterVerifyScanView(APIView):
    permission_classes = [IsPorter]

    @swagger_auto_schema(
        tags=['porter'],
        operation_summary='Verify booking via scan or reference',
        request_body=PorterVerifyScanSerializer,
    )
    def post(self, request):
        serializer = PorterVerifyScanSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        booking_reference = serializer.validated_data['booking_reference']

        booking, error_response = get_porter_booking(request, booking_reference)
        if error_response:
            return error_response

        booking.is_verified = True
        booking.verified_at = timezone.now()
        booking.save(update_fields=['is_verified', 'verified_at', 'updated_at'])

        return Response(
            {
                'data': PorterBookingSerializer(booking, context={'request': request}).data,
                'message': 'Booking verified successfully.',
            },
            status=status.HTTP_200_OK,
        )


class PorterHostelBookingsView(APIView):
    permission_classes = [IsPorter]

    @swagger_auto_schema(
        tags=['porter'],
        operation_summary='List bookings for assigned hostel',
        manual_parameters=[
            openapi.Parameter('is_verified', openapi.IN_QUERY, type=openapi.TYPE_BOOLEAN),
            openapi.Parameter('room', openapi.IN_QUERY, type=openapi.TYPE_STRING),
            openapi.Parameter('floor', openapi.IN_QUERY, type=openapi.TYPE_INTEGER),
        ],
    )
    def get(self, request):
        hostel = get_porter_hostel(request)
        if not hostel:
            return Response(
                {'error': 'No hostel assigned to your porter account.'},
                status=status.HTTP_403_FORBIDDEN,
            )

        bookings = Booking.objects.filter(hostel=hostel).select_related(
            'student', 'student__student_profile',
            'hostel', 'room', 'room__floor', 'bed',
        )

        is_verified = request.query_params.get('is_verified')
        if is_verified is not None:
            bookings = bookings.filter(is_verified=is_verified.lower() in ('true', '1', 'yes'))

        room = request.query_params.get('room')
        if room:
            bookings = bookings.filter(room__room_number__icontains=room)

        floor = request.query_params.get('floor')
        if floor:
            bookings = bookings.filter(room__floor__floor_number=floor)

        return Response(
            {
                'data': PorterBookingSerializer(bookings, many=True, context={'request': request}).data,
                'message': 'Hostel bookings retrieved successfully.',
            },
            status=status.HTTP_200_OK,
        )


class PorterHostelBookingsStatsView(APIView):
    permission_classes = [IsPorter]

    @swagger_auto_schema(
        tags=['porter'],
        operation_summary='Hostel booking statistics',
    )
    def get(self, request):
        hostel = get_porter_hostel(request)
        if not hostel:
            return Response(
                {'error': 'No hostel assigned to your porter account.'},
                status=status.HTTP_403_FORBIDDEN,
            )

        beds_qs = Bed.objects.filter(room__floor__hostel=hostel)
        total_beds = beds_qs.count()
        booked_beds = beds_qs.filter(status=BedStatus.BOOKED).count()
        available_beds = beds_qs.filter(status=BedStatus.AVAILABLE).count()
        verified_count = Booking.objects.filter(hostel=hostel, is_verified=True).count()

        return Response(
            {
                'data': {
                    'total_beds': total_beds,
                    'booked_beds': booked_beds,
                    'available_beds': available_beds,
                    'verified_count': verified_count,
                    'held_beds': beds_qs.filter(status=BedStatus.HELD).count(),
                    'total_bookings': Booking.objects.filter(hostel=hostel).count(),
                },
                'message': 'Statistics retrieved successfully.',
            },
            status=status.HTTP_200_OK,
        )


class PorterArchiveView(APIView):
    permission_classes = [IsPorter]

    @swagger_auto_schema(
        tags=['porter'],
        operation_summary='List archived bookings or semesters for assigned hostel',
        manual_parameters=[
            openapi.Parameter('semester_label', openapi.IN_QUERY, type=openapi.TYPE_STRING),
        ],
    )
    def get(self, request):
        hostel = get_porter_hostel(request)
        if not hostel:
            return Response(
                {'error': 'No hostel assigned to your porter account.'},
                status=status.HTTP_403_FORBIDDEN,
            )

        semester_label = request.query_params.get('semester_label')
        if semester_label:
            archives = BookingArchive.objects.filter(
                hostel_name=hostel.name,
                semester_label=semester_label,
            ).select_related('student', 'student__student_profile')
            from bookings.serializers import BookingArchiveSerializer
            return Response(
                {
                    'data': BookingArchiveSerializer(archives, many=True).data,
                    'message': f'Archived bookings for {semester_label} retrieved successfully.',
                },
                status=status.HTTP_200_OK,
            )
        else:
            labels = BookingArchive.objects.filter(
                hostel_name=hostel.name,
            ).values_list('semester_label', flat=True).distinct().order_by('-semester_label')
            return Response(
                {
                    'data': list(labels),
                    'message': 'Archived semesters retrieved successfully.',
                },
                status=status.HTTP_200_OK,
            )


class PorterRoomListView(APIView):
    permission_classes = [IsPorter]

    @swagger_auto_schema(
        tags=['porter'],
        operation_summary='List rooms in assigned hostel with occupancy counts',
    )
    def get(self, request):
        hostel = get_porter_hostel(request)
        if not hostel:
            return Response(
                {'error': 'No hostel assigned to your porter account.'},
                status=status.HTTP_403_FORBIDDEN,
            )

        rooms = Room.objects.filter(
            floor__hostel=hostel
        ).select_related('floor').prefetch_related('beds')

        data = []
        for room in rooms:
            occupied = room.beds.filter(status=BedStatus.BOOKED).count()
            available = room.beds.filter(status=BedStatus.AVAILABLE).count()
            data.append({
                'room_id': room.id,
                'room_number': room.room_number,
                'floor_label': room.floor.label,
                'floor_number': room.floor.floor_number,
                'total_beds': room.total_beds,
                'occupied_beds': occupied,
                'available_beds': available,
            })

        return Response(
            {
                'data': data,
                'message': 'Room occupancy retrieved successfully.',
            },
            status=status.HTTP_200_OK,
        )


class PorterRoomOccupantsView(APIView):
    permission_classes = [IsPorter]

    @swagger_auto_schema(
        tags=['porter'],
        operation_summary='List confirmed occupants of a specific room',
    )
    def get(self, request, room_id):
        hostel = get_porter_hostel(request)
        if not hostel:
            return Response(
                {'error': 'No hostel assigned to your porter account.'},
                status=status.HTTP_403_FORBIDDEN,
            )

        try:
            room = Room.objects.select_related('floor__hostel').get(
                id=room_id, floor__hostel=hostel
            )
        except Room.DoesNotExist:
            return Response(
                {'error': 'Room not found.'},
                status=status.HTTP_404_NOT_FOUND,
            )

        bookings = Booking.objects.filter(
            room=room,
            payment__status=PaymentStatus.SUCCESS,
        ).select_related('bed', 'student', 'student__student_profile')

        data = []
        for booking in bookings:
            profile = getattr(booking.student, 'student_profile', None)
            data.append({
                'bed_label': booking.bed.bed_label,
                'student_name': booking.student.full_name,
                'matric_number': profile.matric_number if profile else '',
                'email': booking.student.email,
                'phone_number': booking.student.phone_number,
                'booking_reference': booking.booking_reference,
                'is_verified': booking.is_verified,
                'verified_at': booking.verified_at,
            })

        return Response(
            {
                'data': data,
                'message': f'Occupants for room {room.room_number} retrieved successfully.',
            },
            status=status.HTTP_200_OK,
        )