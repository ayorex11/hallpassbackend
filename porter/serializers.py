from rest_framework import serializers

from bookings.serializers import BookingSerializer


class PorterVerifyScanSerializer(serializers.Serializer):
    booking_reference = serializers.CharField(max_length=20)


class PorterBookingSerializer(BookingSerializer):
    student_email = serializers.CharField(source='student.email', read_only=True)
    student_phone = serializers.CharField(source='student.phone_number', read_only=True)
    floor_label = serializers.CharField(source='room.floor.label', read_only=True)
    floor_number = serializers.IntegerField(source='room.floor.floor_number', read_only=True)

    class Meta(BookingSerializer.Meta):
        fields = BookingSerializer.Meta.fields + [
            'student_email',
            'student_phone',
            'floor_label',
            'floor_number',
        ]


class RoomOccupancySerializer(serializers.Serializer):
    room_id = serializers.IntegerField()
    room_number = serializers.CharField()
    floor_label = serializers.CharField()
    floor_number = serializers.IntegerField()
    total_beds = serializers.IntegerField()
    occupied_beds = serializers.IntegerField()
    available_beds = serializers.IntegerField()


class OccupantSerializer(serializers.Serializer):
    bed_label = serializers.CharField()
    student_name = serializers.CharField()
    matric_number = serializers.CharField()
    email = serializers.CharField()
    phone_number = serializers.CharField()
    booking_reference = serializers.CharField()
    is_verified = serializers.BooleanField()
    verified_at = serializers.DateTimeField(allow_null=True)