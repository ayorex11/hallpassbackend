from drf_yasg import openapi
from drf_yasg.utils import swagger_auto_schema
from rest_framework import status
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework_simplejwt.tokens import RefreshToken
from rest_framework_simplejwt.views import TokenRefreshView

from accounts.permissions import IsAdminUser
from accounts.serializers import (
    ChangePasswordSerializer,
    LoginSerializer,
    LogoutSerializer,
    MeSerializer,
    PorterRegisterSerializer,
    ProfileUpdateSerializer,
    StudentRegisterSerializer,
)
from accounts.models import CustomUser, PorterProfile
from hostels.models import Hostel


class StudentRegisterView(APIView):
    permission_classes = [AllowAny]

    @swagger_auto_schema(
        tags=['auth'],
        operation_summary='Register a student',
        operation_description='Create a new student account with profile.',
        request_body=StudentRegisterSerializer,
        responses={
            201: openapi.Response('Student registered', schema=openapi.Schema(
                type=openapi.TYPE_OBJECT,
                properties={
                    'data': openapi.Schema(type=openapi.TYPE_OBJECT),
                    'message': openapi.Schema(type=openapi.TYPE_STRING),
                },
            )),
            400: openapi.Response('Validation error'),
        },
        security=[],
    )
    def post(self, request):
        serializer = StudentRegisterSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = serializer.save()
        refresh = RefreshToken.for_user(user)
        return Response(
            {
                'data': {
                    'user': MeSerializer(user).data,
                    'tokens': {
                        'access': str(refresh.access_token),
                        'refresh': str(refresh),
                    },
                },
                'message': 'Student registered successfully.',
            },
            status=status.HTTP_201_CREATED,
        )


class PorterRegisterView(APIView):
    permission_classes = [IsAuthenticated, IsAdminUser]

    @swagger_auto_schema(
        tags=['auth'],
        operation_summary='Register a porter (admin only)',
        operation_description='Create a porter account assigned to a hostel.',
        request_body=PorterRegisterSerializer,
        responses={201: 'Porter created', 400: 'Validation error', 403: 'Forbidden'},
    )
    def post(self, request):
        serializer = PorterRegisterSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = serializer.save()
        return Response(
            {
                'data': MeSerializer(user).data,
                'message': 'Porter registered successfully.',
            },
            status=status.HTTP_201_CREATED,
        )


class LoginView(APIView):
    permission_classes = [AllowAny]

    @swagger_auto_schema(
        tags=['auth'],
        operation_summary='Login',
        operation_description='Authenticate and receive JWT access and refresh tokens.',
        request_body=LoginSerializer,
        responses={
            200: openapi.Response('Login successful'),
            400: openapi.Response('Invalid credentials'),
        },
        security=[],
    )
    def post(self, request):
        serializer = LoginSerializer(data=request.data, context={'request': request})
        serializer.is_valid(raise_exception=True)
        user = serializer.validated_data['user']
        refresh = RefreshToken.for_user(user)
        return Response(
            {
                'data': {
                    'user': MeSerializer(user).data,
                    'tokens': {
                        'access': str(refresh.access_token),
                        'refresh': str(refresh),
                    },
                },
                'message': 'Login successful.',
            },
            status=status.HTTP_200_OK,
        )


class MeView(APIView):
    permission_classes = [IsAuthenticated]

    @swagger_auto_schema(
        tags=['auth'],
        operation_summary='Current user profile',
        operation_description='Returns the authenticated user profile based on role.',
        responses={200: MeSerializer, 401: 'Unauthorized'},
    )
    def get(self, request):
        return Response(
            {
                'data': MeSerializer(request.user).data,
                'message': 'Profile retrieved successfully.',
            },
            status=status.HTTP_200_OK,
        )

    @swagger_auto_schema(
        tags=['auth'],
        operation_summary='Update profile',
        request_body=ProfileUpdateSerializer,
    )
    def patch(self, request):
        serializer = ProfileUpdateSerializer(data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        user = serializer.update(request.user, serializer.validated_data)
        return Response(
            {
                'data': MeSerializer(user).data,
                'message': 'Profile updated successfully.',
            },
            status=status.HTTP_200_OK,
        )


class ChangePasswordView(APIView):
    permission_classes = [IsAuthenticated]

    @swagger_auto_schema(
        tags=['auth'],
        operation_summary='Change password',
        request_body=ChangePasswordSerializer,
    )
    def post(self, request):
        serializer = ChangePasswordSerializer(data=request.data, context={'request': request})
        serializer.is_valid(raise_exception=True)
        request.user.set_password(serializer.validated_data['new_password'])
        request.user.save(update_fields=['password'])
        return Response(
            {'data': None, 'message': 'Password changed successfully.'},
            status=status.HTTP_200_OK,
        )


class LogoutView(APIView):
    permission_classes = [IsAuthenticated]

    @swagger_auto_schema(
        tags=['auth'],
        operation_summary='Logout',
        request_body=LogoutSerializer,
    )
    def post(self, request):
        serializer = LogoutSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        refresh = serializer.validated_data.get('refresh')
        if refresh:
            try:
                token = RefreshToken(refresh)
                token.blacklist()
            except Exception:
                pass
        return Response(
            {'data': None, 'message': 'Logged out successfully.'},
            status=status.HTTP_200_OK,
        )


class TokenRefreshDocView(TokenRefreshView):
    @swagger_auto_schema(
        tags=['auth'],
        operation_summary='Refresh access token',
        operation_description='Exchange a valid refresh token for a new access token.',
        responses={200: 'New access token', 401: 'Invalid refresh token'},
        security=[],
    )
    def post(self, request, *args, **kwargs):
        response = super().post(request, *args, **kwargs)
        if response.status_code == 200:
            return Response(
                {
                    'data': response.data,
                    'message': 'Token refreshed successfully.',
                },
                status=status.HTTP_200_OK,
            )
        return response


class PorterListView(APIView):
    permission_classes = [IsAuthenticated, IsAdminUser]

    @swagger_auto_schema(
        tags=['auth'],
        operation_summary='List all porters (admin only)',
    )
    def get(self, request):
        from accounts.serializers import PorterListSerializer
        porters = CustomUser.objects.filter(
            role='porter'
        ).select_related('porter_profile__assigned_hostel')
        return Response(
            {
                'data': PorterListSerializer(porters, many=True).data,
                'message': 'Porters retrieved successfully.',
            },
            status=status.HTTP_200_OK,
        )


class PorterAssignHostelView(APIView):
    permission_classes = [IsAuthenticated, IsAdminUser]

    @swagger_auto_schema(
        tags=['auth'],
        operation_summary='Assign or unassign a porter to a hostel (admin only)',
    )
    def patch(self, request, porter_id):
        from accounts.serializers import (
            PorterAssignHostelSerializer,
            PorterListSerializer,
        )
        try:
            porter = CustomUser.objects.get(id=porter_id, role='porter')
        except CustomUser.DoesNotExist:
            return Response(
                {'error': 'Porter not found.'},
                status=status.HTTP_404_NOT_FOUND,
            )

        serializer = PorterAssignHostelSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        hostel_id = serializer.validated_data['hostel_id']

        profile, _ = PorterProfile.objects.get_or_create(user=porter)

        if hostel_id is None:
            profile.assigned_hostel = None
        else:
            try:
                hostel = Hostel.objects.get(id=hostel_id)
                profile.assigned_hostel = hostel
            except Hostel.DoesNotExist:
                return Response(
                    {'error': 'Hostel not found.'},
                    status=status.HTTP_404_NOT_FOUND,
                )

        profile.save()
        porter.refresh_from_db()

        return Response(
            {
                'data': PorterListSerializer(porter).data,
                'message': 'Porter hostel assignment updated successfully.',
            },
            status=status.HTTP_200_OK,
        )