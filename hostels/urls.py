from django.urls import path

from hostels.views import (
    FloorListCreateView,
    FloorRoomCreateView,
    HostelDetailView,
    HostelListCreateView,
    RoomBedListCreateView,
    RoomDetailView,
    RoomListByFloorView,
)

urlpatterns = [
    path('', HostelListCreateView.as_view(), name='hostel-list-create'),
    path('<int:pk>/', HostelDetailView.as_view(), name='hostel-detail'),
    path('<int:hostel_id>/floors/', FloorListCreateView.as_view(), name='floor-list-create'),
    path(
        '<int:hostel_id>/floors/<int:floor_id>/rooms/',
        RoomListByFloorView.as_view(),
        name='room-list-by-floor',
    ),
]

floor_urlpatterns = [
    path('<int:floor_id>/rooms/', FloorRoomCreateView.as_view(), name='floor-room-create'),
]

room_urlpatterns = [
    path('<int:room_id>/', RoomDetailView.as_view(), name='room-detail'),
    path('<int:room_id>/beds/', RoomBedListCreateView.as_view(), name='room-bed-list-create'),
]
