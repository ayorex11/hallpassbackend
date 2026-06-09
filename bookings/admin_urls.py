from django.urls import path

from bookings.admin_views import (
    BookingArchiveListView,
    SemesterResetListView,
    SemesterResetView,
)

urlpatterns = [
    path('semester/reset/', SemesterResetView.as_view(), name='admin-semester-reset'),
    path('semester/resets/', SemesterResetListView.as_view(), name='admin-semester-resets'),
    path('bookings/archive/', BookingArchiveListView.as_view(), name='admin-booking-archive'),
]
