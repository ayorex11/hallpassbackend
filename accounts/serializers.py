from django.contrib.auth import authenticate
from django.contrib.auth.password_validation import validate_password
from rest_framework import serializers

from accounts.models import CustomUser, Role, StudentProfile, PorterProfile


class StudentRegisterSerializer(serializers.Serializer):
    full_name = serializers.CharField(max_length=255)
    email = serializers.EmailField()
    matric_number = serializers.CharField(max_length=50)
    phone_number = serializers.CharField(max_length=20)
    password = serializers.CharField(write_only=True, min_length=8)
    password_confirm = serializers.CharField(write_only=True, min_length=8)

    def validate_email(self, value):
        if CustomUser.objects.filter(email__iexact=value).exists():
            raise serializers.ValidationError('A user with this email already exists.')
        return value.lower()

    def validate_matric_number(self, value):
        if StudentProfile.objects.filter(matric_number__iexact=value).exists():
            raise serializers.ValidationError('This matric number is already registered.')
        return value.upper()

    def validate(self, attrs):
        if attrs['password'] != attrs['password_confirm']:
            raise serializers.ValidationError({'password_confirm': 'Passwords do not match.'})
        validate_password(attrs['password'])
        return attrs

    def create(self, validated_data):
        validated_data.pop('password_confirm')
        password = validated_data.pop('password')
        user = CustomUser.objects.create_user(
            email=validated_data['email'],
            full_name=validated_data['full_name'],
            phone_number=validated_data['phone_number'],
            role=Role.STUDENT,
            password=password,
        )
        StudentProfile.objects.create(
            user=user,
            matric_number=validated_data['matric_number'],
        )
        return user


class PorterRegisterSerializer(serializers.Serializer):
    full_name = serializers.CharField(max_length=255)
    email = serializers.EmailField()
    phone_number = serializers.CharField(max_length=20)
    assigned_hostel_id = serializers.IntegerField(required=False, allow_null=True)
    password = serializers.CharField(write_only=True, min_length=8)
    password_confirm = serializers.CharField(write_only=True, min_length=8)

    def validate_email(self, value):
        if CustomUser.objects.filter(email__iexact=value).exists():
            raise serializers.ValidationError('A user with this email already exists.')
        return value.lower()

    def validate(self, attrs):
        if attrs['password'] != attrs['password_confirm']:
            raise serializers.ValidationError({'password_confirm': 'Passwords do not match.'})
        validate_password(attrs['password'])
        return attrs

    def validate_assigned_hostel_id(self, value):
        if value is not None:
            from hostels.models import Hostel
            if not Hostel.objects.filter(pk=value).exists():
                raise serializers.ValidationError('Hostel not found.')
        return value

    def create(self, validated_data):
        validated_data.pop('password_confirm')
        password = validated_data.pop('password')
        hostel_id = validated_data.pop('assigned_hostel_id', None)
        user = CustomUser.objects.create_user(
            email=validated_data['email'],
            full_name=validated_data['full_name'],
            phone_number=validated_data['phone_number'],
            role=Role.PORTER,
            password=password,
        )
        PorterProfile.objects.create(
            user=user,
            assigned_hostel_id=hostel_id,
        )
        return user


class LoginSerializer(serializers.Serializer):
    email = serializers.EmailField()
    password = serializers.CharField(write_only=True)

    def validate(self, attrs):
        email = attrs.get('email', '').strip().lower()
        password = attrs.get('password')
        attrs['email'] = email

        user = authenticate(
            request=self.context.get('request'),
            username=email,
            password=password,
        )
        if not user:
            raise serializers.ValidationError('Invalid email or password.')
        if not user.is_active:
            raise serializers.ValidationError('This account has been deactivated.')
        attrs['user'] = user
        return attrs


class StudentProfileSerializer(serializers.ModelSerializer):
    class Meta:
        model = StudentProfile
        fields = ['matric_number', 'created_at', 'updated_at']


class PorterProfileSerializer(serializers.ModelSerializer):
    assigned_hostel_id = serializers.IntegerField(source='assigned_hostel.id', read_only=True, allow_null=True)
    assigned_hostel_name = serializers.CharField(source='assigned_hostel.name', read_only=True, allow_null=True)

    class Meta:
        model = PorterProfile
        fields = [
            'assigned_hostel_id',
            'assigned_hostel_name',
            'created_at',
            'updated_at',
        ]


class ProfileUpdateSerializer(serializers.Serializer):
    full_name = serializers.CharField(max_length=255, required=False)
    phone_number = serializers.CharField(max_length=20, required=False)

    def update(self, instance, validated_data):
        for field, value in validated_data.items():
            setattr(instance, field, value)
        instance.save(update_fields=list(validated_data.keys()) + ['updated_at'])
        return instance


class ChangePasswordSerializer(serializers.Serializer):
    current_password = serializers.CharField(write_only=True)
    new_password = serializers.CharField(write_only=True, min_length=8)
    new_password_confirm = serializers.CharField(write_only=True, min_length=8)

    def validate(self, attrs):
        if attrs['new_password'] != attrs['new_password_confirm']:
            raise serializers.ValidationError({'new_password_confirm': 'Passwords do not match.'})
        validate_password(attrs['new_password'])
        return attrs

    def validate_current_password(self, value):
        user = self.context['request'].user
        if not user.check_password(value):
            raise serializers.ValidationError('Current password is incorrect.')
        return value


class LogoutSerializer(serializers.Serializer):
    refresh = serializers.CharField(required=False, allow_blank=True)


class MeSerializer(serializers.ModelSerializer):
    student_profile = StudentProfileSerializer(read_only=True)
    porter_profile = PorterProfileSerializer(read_only=True)

    class Meta:
        model = CustomUser
        fields = [
            'id',
            'email',
            'full_name',
            'phone_number',
            'role',
            'is_active',
            'date_joined',
            'student_profile',
            'porter_profile',
        ]
        read_only_fields = fields


class PorterListSerializer(serializers.ModelSerializer):
    assigned_hostel_id = serializers.IntegerField(
        source='porter_profile.assigned_hostel_id', read_only=True
    )
    assigned_hostel_name = serializers.SerializerMethodField()

    class Meta:
        model = CustomUser
        fields = ['id', 'full_name', 'email', 'phone_number', 'assigned_hostel_id', 'assigned_hostel_name']

    def get_assigned_hostel_name(self, obj):
        profile = getattr(obj, 'porter_profile', None)
        if profile and profile.assigned_hostel:
            return profile.assigned_hostel.name
        return None


class PorterAssignHostelSerializer(serializers.Serializer):
    hostel_id = serializers.IntegerField(allow_null=True, required=True)