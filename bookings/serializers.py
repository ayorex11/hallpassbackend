from rest_framework import serializers

from bookings.models import Booking, BookingArchive, HoldMembership, HoldSession, Payment, SemesterReset
from hostels.serializers import RoomSerializer


class SoloInitiateSerializer(serializers.Serializer):
    room_id = serializers.IntegerField()


class GroupCreateHoldSerializer(serializers.Serializer):
    room_id = serializers.IntegerField()
    group_size = serializers.IntegerField(min_value=2)


class GroupJoinHoldSerializer(serializers.Serializer):
    hold_code = serializers.CharField(max_length=8)


class GroupInitiatePaymentSerializer(serializers.Serializer):
    hold_code = serializers.CharField(max_length=8)


class HoldMembershipSerializer(serializers.ModelSerializer):
    student_name = serializers.CharField(source='student.full_name', read_only=True)
    student_email = serializers.CharField(source='student.email', read_only=True)
    bed_label = serializers.CharField(source='bed.bed_label', read_only=True)
    payment_status = serializers.SerializerMethodField()

    class Meta:
        model = HoldMembership
        fields = [
            'id', 'student_name', 'student_email', 'bed_label',
            'joined_at', 'has_paid', 'payment_status',
        ]

    def get_payment_status(self, obj):
        if hasattr(obj, 'payment'):
            return obj.payment.status
        return None


class HoldSessionStatusSerializer(serializers.ModelSerializer):
    memberships = HoldMembershipSerializer(many=True, read_only=True)
    room_detail = RoomSerializer(source='room', read_only=True)
    time_remaining_seconds = serializers.SerializerMethodField()

    class Meta:
        model = HoldSession
        fields = [
            'id', 'hold_code', 'max_occupants', 'status',
            'created_at', 'expires_at', 'time_remaining_seconds',
            'memberships', 'room_detail',
        ]

    def get_time_remaining_seconds(self, obj):
        from django.utils import timezone
        if obj.status != 'active':
            return 0
        delta = obj.expires_at - timezone.now()
        return max(0, int(delta.total_seconds()))


class BookingSerializer(serializers.ModelSerializer):
    student_name = serializers.CharField(source='student.full_name', read_only=True)
    matric_number = serializers.SerializerMethodField()
    hostel_name = serializers.CharField(source='hostel.name', read_only=True)
    room_number = serializers.CharField(source='room.room_number', read_only=True)
    bed_label = serializers.CharField(source='bed.bed_label', read_only=True)
    receipt_qr_url = serializers.SerializerMethodField()

    class Meta:
        model = Booking
        fields = [
            'id', 'booking_reference', 'student_name', 'matric_number',
            'hostel_name', 'room_number', 'bed_label',
            'receipt_qr_url', 'is_verified', 'verified_at', 'created_at',
        ]

    def get_matric_number(self, obj):
        if hasattr(obj.student, 'student_profile'):
            return obj.student.student_profile.matric_number
        return None

    def get_receipt_qr_url(self, obj):
        if obj.receipt_qr:
            request = self.context.get('request')
            if request:
                return request.build_absolute_uri(obj.receipt_qr.url)
            return obj.receipt_qr.url
        return None


class PaymentInitiateResponseSerializer(serializers.Serializer):
    hold_code = serializers.CharField()
    paystack_authorization_url = serializers.URLField()
    paystack_reference = serializers.CharField()
    expires_at = serializers.DateTimeField()


class SemesterResetTriggerSerializer(serializers.Serializer):
    semester_label = serializers.CharField(max_length=50)

    def validate_semester_label(self, value):
        label = value.strip()
        if not label:
            raise serializers.ValidationError('Semester label is required.')
        return label


class SemesterResetSerializer(serializers.ModelSerializer):
    triggered_by_name = serializers.CharField(source='triggered_by.full_name', read_only=True, allow_null=True)

    class Meta:
        model = SemesterReset
        fields = [
            'id', 'semester_label', 'triggered_by', 'triggered_by_name',
            'triggered_at', 'bookings_archived', 'beds_reset',
        ]
        read_only_fields = fields


class BookingArchiveSerializer(serializers.ModelSerializer):
    student_name = serializers.CharField(source='student.full_name', read_only=True)
    matric_number = serializers.SerializerMethodField()

    class Meta:
        model = BookingArchive
        fields = [
            'id', 'original_booking_id', 'student', 'student_name', 'matric_number',
            'hostel_name', 'floor_label', 'room_number', 'bed_label',
            'booking_reference', 'amount_paid', 'semester_label',
            'archived_at', 'receipt_qr_url',
        ]
        read_only_fields = fields

    def get_matric_number(self, obj):
        if hasattr(obj.student, 'student_profile'):
            return obj.student.student_profile.matric_number
        return None
