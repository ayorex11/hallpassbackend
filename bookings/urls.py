from django.urls import path

from bookings.views import (
    GroupCreateHoldView,
    GroupInitiatePaymentView,
    GroupJoinHoldView,
    HoldStatusView,
    MyBookingDetailView,
    MyBookingsListView,
    PaystackWebhookView,
    SoloInitiateView,
)
from bookings.admin_views import MyBookingHistoryView

urlpatterns = [
    path('solo/initiate/', SoloInitiateView.as_view(), name='solo-initiate'),
    path('group/create-hold/', GroupCreateHoldView.as_view(), name='group-create-hold'),
    path('group/join-hold/', GroupJoinHoldView.as_view(), name='group-join-hold'),
    path('group/initiate-payment/', GroupInitiatePaymentView.as_view(), name='group-initiate-payment'),
    path('paystack/webhook/', PaystackWebhookView.as_view(), name='paystack-webhook'),
    path('my-bookings/', MyBookingsListView.as_view(), name='my-bookings'),
    path('my-history/', MyBookingHistoryView.as_view(), name='my-history'),
    path(
        'my-bookings/<str:booking_reference>/',
        MyBookingDetailView.as_view(),
        name='my-booking-detail',
    ),
    path('hold-status/<str:hold_code>/', HoldStatusView.as_view(), name='hold-status'),
]
