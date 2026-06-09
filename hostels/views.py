from drf_yasg import openapi
from drf_yasg.utils import swagger_auto_schema
from rest_framework import status
from rest_framework.generics import RetrieveAPIView
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.permissions import IsAdminUser
from hostels.models import Bed, Floor, Hostel, Room
from hostels.serializers import (
    BedBulkCreateSerializer,
    BedCreateSerializer,
    BedSerializer,
    FloorCreateSerializer,
    FloorSerializer,
    HostelCreateSerializer,
    HostelSerializer,
    RoomCreateSerializer,
    RoomListSerializer,
    RoomSerializer,
)


class HostelListCreateView(APIView):
    @swagger_auto_schema(
        tags=['hostels'],
        operation_summary='List active hostels',
        operation_description='Public endpoint listing all active hostels.',
        security=[],
    )
    def get(self, request):
        # Lazy bed availability cleanup: expire old holds before computing availability.
        from bookings.utils import expire_all_expired_holds
        expire_all_expired_holds()
        hostels = Hostel.objects.filter(is_active=True)
        return Response(
            {
                'data': HostelSerializer(hostels, many=True, context={'request': request}).data,
                'message': 'Hostels retrieved successfully.',
            },
            status=status.HTTP_200_OK,
        )

    @swagger_auto_schema(
        tags=['hostels'],
        operation_summary='Create hostel (admin)',
        request_body=HostelCreateSerializer,
        responses={201: HostelSerializer, 400: 'Validation error', 403: 'Forbidden'},
    )
    def post(self, request):
        if not IsAdminUser().has_permission(request, self):
            return Response({'detail': 'Admin access required.'}, status=status.HTTP_403_FORBIDDEN)
        serializer = HostelCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        hostel = serializer.save()
        return Response(
            {'data': HostelSerializer(hostel).data, 'message': 'Hostel created successfully.'},
            status=status.HTTP_201_CREATED,
        )


class HostelDetailView(RetrieveAPIView):
    permission_classes = [AllowAny]
    serializer_class = HostelSerializer
    queryset = Hostel.objects.filter(is_active=True)

    @swagger_auto_schema(
        tags=['hostels'],
        operation_summary='Hostel detail',
        security=[],
    )
    def get(self, request, *args, **kwargs):
        from bookings.utils import expire_all_expired_holds
        expire_all_expired_holds()
        instance = self.get_object()
        return Response(
            {
                'data': self.get_serializer(instance, context={'request': request}).data,
                'message': 'Hostel retrieved successfully.',
            },
            status=status.HTTP_200_OK,
        )


class FloorListCreateView(APIView):
    @swagger_auto_schema(
        tags=['hostels'],
        operation_summary='List floors in a hostel',
        security=[],
    )
    def get(self, request, hostel_id):
        hostel = Hostel.objects.filter(pk=hostel_id, is_active=True).first()
        if not hostel:
            return Response({'error': 'Hostel not found.'}, status=status.HTTP_404_NOT_FOUND)
        floors = Floor.objects.filter(hostel=hostel)
        return Response(
            {'data': FloorSerializer(floors, many=True).data, 'message': 'Floors retrieved successfully.'},
            status=status.HTTP_200_OK,
        )

    @swagger_auto_schema(
        tags=['hostels'],
        operation_summary='Create floor (admin)',
        request_body=FloorCreateSerializer,
    )
    def post(self, request, hostel_id):
        if not IsAdminUser().has_permission(request, self):
            return Response({'detail': 'Admin access required.'}, status=status.HTTP_403_FORBIDDEN)
        hostel = Hostel.objects.filter(pk=hostel_id).first()
        if not hostel:
            return Response({'error': 'Hostel not found.'}, status=status.HTTP_404_NOT_FOUND)
        serializer = FloorCreateSerializer(data=request.data, context={'hostel': hostel})
        serializer.is_valid(raise_exception=True)
        floor = serializer.save()
        return Response(
            {'data': FloorSerializer(floor).data, 'message': 'Floor created successfully.'},
            status=status.HTTP_201_CREATED,
        )


class RoomListByFloorView(APIView):
    permission_classes = [AllowAny]

    @swagger_auto_schema(
        tags=['hostels'],
        operation_summary='List rooms on a floor',
        security=[],
    )
    def get(self, request, hostel_id, floor_id):
        from bookings.utils import expire_all_expired_holds
        expire_all_expired_holds()
        floor = Floor.objects.filter(pk=floor_id, hostel_id=hostel_id).first()
        if not floor:
            return Response({'error': 'Floor not found.'}, status=status.HTTP_404_NOT_FOUND)
        rooms = Room.objects.filter(floor=floor).prefetch_related('beds')
        return Response(
            {'data': RoomListSerializer(rooms, many=True).data, 'message': 'Rooms retrieved successfully.'},
            status=status.HTTP_200_OK,
        )


class FloorRoomCreateView(APIView):
    permission_classes = [IsAdminUser]

    @swagger_auto_schema(
        tags=['hostels'],
        operation_summary='Create room on a floor (admin)',
        request_body=RoomCreateSerializer,
    )
    def post(self, request, floor_id):
        floor = Floor.objects.filter(pk=floor_id).first()
        if not floor:
            return Response({'error': 'Floor not found.'}, status=status.HTTP_404_NOT_FOUND)
        serializer = RoomCreateSerializer(data=request.data, context={'floor': floor})
        serializer.is_valid(raise_exception=True)
        room = serializer.save()
        return Response(
            {'data': RoomSerializer(room).data, 'message': 'Room created successfully.'},
            status=status.HTTP_201_CREATED,
        )


class RoomDetailView(APIView):
    permission_classes = [AllowAny]

    @swagger_auto_schema(
        tags=['hostels'],
        operation_summary='Room detail with beds',
        security=[],
    )
    def get(self, request, room_id):
        from bookings.utils import expire_all_expired_holds
        expire_all_expired_holds()
        room = Room.objects.filter(pk=room_id).prefetch_related('beds', 'floor__hostel').first()
        if not room:
            return Response({'error': 'Room not found.'}, status=status.HTTP_404_NOT_FOUND)
        return Response(
            {'data': RoomSerializer(room).data, 'message': 'Room retrieved successfully.'},
            status=status.HTTP_200_OK,
        )


class RoomBedListCreateView(APIView):
    @swagger_auto_schema(
        tags=['hostels'],
        operation_summary='List beds in a room',
        security=[],
    )
    def get(self, request, room_id):
        from bookings.utils import expire_all_expired_holds
        expire_all_expired_holds()
        room = Room.objects.filter(pk=room_id).first()
        if not room:
            return Response({'error': 'Room not found.'}, status=status.HTTP_404_NOT_FOUND)
        beds = Bed.objects.filter(room=room)
        return Response(
            {'data': BedSerializer(beds, many=True).data, 'message': 'Beds retrieved successfully.'},
            status=status.HTTP_200_OK,
        )

    @swagger_auto_schema(
        tags=['hostels'],
        operation_summary='Create bed(s) in a room (admin)',
        request_body=openapi.Schema(
            type=openapi.TYPE_OBJECT,
            properties={
                'bed_label': openapi.Schema(type=openapi.TYPE_STRING),
                'beds': openapi.Schema(type=openapi.TYPE_ARRAY, items=openapi.Items(type=openapi.TYPE_STRING)),
            },
        ),
    )
    def post(self, request, room_id):
        if not IsAdminUser().has_permission(request, self):
            return Response({'detail': 'Admin access required.'}, status=status.HTTP_403_FORBIDDEN)
        room = Room.objects.filter(pk=room_id).first()
        if not room:
            return Response({'error': 'Room not found.'}, status=status.HTTP_404_NOT_FOUND)

        created_beds = []
        if 'beds' in request.data:
            serializer = BedBulkCreateSerializer(data=request.data)
            serializer.is_valid(raise_exception=True)
            for label in serializer.validated_data['beds']:
                if Bed.objects.filter(room=room, bed_label=label).exists():
                    return Response(
                        {'error': f'Bed "{label}" already exists in this room.'},
                        status=status.HTTP_400_BAD_REQUEST,
                    )
                bed = Bed.objects.create(room=room, bed_label=label)
                created_beds.append(bed)
            room.total_beds = room.beds.count()
            room.save(update_fields=['total_beds', 'updated_at'])
        else:
            serializer = BedCreateSerializer(data=request.data, context={'room': room})
            serializer.is_valid(raise_exception=True)
            bed = Bed.objects.create(room=room, bed_label=serializer.validated_data['bed_label'])
            created_beds.append(bed)
            room.total_beds = room.beds.count()
            room.save(update_fields=['total_beds', 'updated_at'])

        return Response(
            {
                'data': BedSerializer(created_beds, many=True).data,
                'message': f'{len(created_beds)} bed(s) created successfully.',
            },
            status=status.HTTP_201_CREATED,
        )
