from django.urls import path

from porter.views import (
    PorterArchiveView,
    PorterHostelBookingsStatsView,
    PorterHostelBookingsView,
    PorterRoomListView,
    PorterRoomOccupantsView,
    PorterVerifyReferenceView,
    PorterVerifyScanView,
)

urlpatterns = [
    path('verify/scan/', PorterVerifyScanView.as_view(), name='porter-verify-scan'),
    path('verify/<str:booking_reference>/', PorterVerifyReferenceView.as_view(), name='porter-verify'),
    path('hostel-bookings/', PorterHostelBookingsView.as_view(), name='porter-hostel-bookings'),
    path('hostel-bookings/stats/', PorterHostelBookingsStatsView.as_view(), name='porter-hostel-stats'),
    path('archive/', PorterArchiveView.as_view(), name='porter-archive'),
    path('rooms/', PorterRoomListView.as_view(), name='porter-room-list'),
    path('rooms/<int:room_id>/occupants/', PorterRoomOccupantsView.as_view(), name='porter-room-occupants'),
]