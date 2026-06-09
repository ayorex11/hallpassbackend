from rest_framework import serializers

from hostels.models import Bed, BedStatus, Floor, Hostel, Room


class BedSerializer(serializers.ModelSerializer):
    class Meta:
        model = Bed
        fields = [
            'id', 'bed_label', 'status', 'occupant',
            'created_at', 'updated_at',
        ]
        read_only_fields = ['id', 'status', 'occupant', 'created_at', 'updated_at']


class BedCreateSerializer(serializers.Serializer):
    bed_label = serializers.CharField(max_length=50)

    def validate_bed_label(self, value):
        room = self.context['room']
        if Bed.objects.filter(room=room, bed_label=value).exists():
            raise serializers.ValidationError(f'Bed "{value}" already exists in this room.')
        return value


class BedBulkCreateSerializer(serializers.Serializer):
    beds = serializers.ListField(
        child=serializers.CharField(max_length=50),
        min_length=1,
        help_text='List of bed labels to create',
    )


class RoomSerializer(serializers.ModelSerializer):
    beds = BedSerializer(many=True, read_only=True)
    floor_id = serializers.IntegerField(source='floor.id', read_only=True)
    floor_label = serializers.CharField(source='floor.label', read_only=True)
    hostel_id = serializers.IntegerField(source='floor.hostel.id', read_only=True)
    hostel_name = serializers.CharField(source='floor.hostel.name', read_only=True)
    price_per_bed = serializers.DecimalField(
        source='floor.hostel.price_per_bed',
        max_digits=12,
        decimal_places=2,
        read_only=True,
    )
    available_beds_count = serializers.SerializerMethodField()
    image_url = serializers.SerializerMethodField()

    class Meta:
        model = Room
        fields = [
            'id', 'room_number', 'total_beds', 'status', 'image', 'image_url',
            'floor_id', 'floor_label', 'hostel_id', 'hostel_name',
            'price_per_bed', 'available_beds_count', 'beds',
            'created_at', 'updated_at',
        ]

    def get_available_beds_count(self, obj):
        return obj.beds.filter(status='available').count()

    def get_image_url(self, obj):
        if not obj.image:
            return None
        request = self.context.get('request')
        if request:
            return request.build_absolute_uri(obj.image.url)
        return obj.image.url


class RoomListSerializer(serializers.ModelSerializer):
    available_beds_count = serializers.SerializerMethodField()
    beds = BedSerializer(many=True, read_only=True)
    image_url = serializers.SerializerMethodField()

    class Meta:
        model = Room
        fields = [
            'id', 'room_number', 'total_beds', 'status', 'image', 'image_url',
            'available_beds_count', 'beds',
            'created_at', 'updated_at',
        ]

    def get_available_beds_count(self, obj):
        return obj.beds.filter(status='available').count()

    def get_image_url(self, obj):
        if not obj.image:
            return None
        request = self.context.get('request')
        if request:
            return request.build_absolute_uri(obj.image.url)
        return obj.image.url


class RoomCreateSerializer(serializers.ModelSerializer):
    class Meta:
        model = Room
        fields = ['room_number', 'total_beds', 'image']

    def validate(self, attrs):
        floor = self.context['floor']
        if Room.objects.filter(floor=floor, room_number=attrs['room_number']).exists():
            raise serializers.ValidationError({'room_number': 'Room already exists on this floor.'})
        return attrs

    def create(self, validated_data):
        return Room.objects.create(floor=self.context['floor'], **validated_data)


class FloorSerializer(serializers.ModelSerializer):
    class Meta:
        model = Floor
        fields = ['id', 'floor_number', 'label', 'created_at', 'updated_at']
        read_only_fields = ['id', 'created_at', 'updated_at']


class FloorCreateSerializer(serializers.ModelSerializer):
    class Meta:
        model = Floor
        fields = ['floor_number', 'label']

    def validate(self, attrs):
        hostel = self.context['hostel']
        if Floor.objects.filter(hostel=hostel, floor_number=attrs['floor_number']).exists():
            raise serializers.ValidationError({'floor_number': 'Floor number already exists.'})
        return attrs

    def create(self, validated_data):
        return Floor.objects.create(hostel=self.context['hostel'], **validated_data)


class HostelSerializer(serializers.ModelSerializer):
    floors_count = serializers.SerializerMethodField()
    available_beds_count = serializers.SerializerMethodField()
    total_beds_count = serializers.SerializerMethodField()
    image_url = serializers.SerializerMethodField()

    class Meta:
        model = Hostel
        fields = [
            'id', 'name', 'gender', 'description', 'price_per_bed',
            'image', 'image_url', 'is_active', 'floors_count',
            'available_beds_count', 'total_beds_count',
            'created_at', 'updated_at',
        ]
        read_only_fields = ['id', 'created_at', 'updated_at']

    def get_floors_count(self, obj):
        return obj.floors.count()

    def get_available_beds_count(self, obj):
        return Bed.objects.filter(room__floor__hostel=obj, status=BedStatus.AVAILABLE).count()

    def get_total_beds_count(self, obj):
        return Bed.objects.filter(room__floor__hostel=obj).count()

    def get_image_url(self, obj):
        if not obj.image:
            return None
        request = self.context.get('request')
        if request:
            return request.build_absolute_uri(obj.image.url)
        return obj.image.url


class HostelCreateSerializer(serializers.ModelSerializer):
    class Meta:
        model = Hostel
        fields = ['name', 'gender', 'description', 'price_per_bed', 'image', 'is_active']
