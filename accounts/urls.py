from django.urls import path

from accounts.views import (
    ChangePasswordView,
    LoginView,
    LogoutView,
    MeView,
    PorterAssignHostelView,
    PorterListView,
    PorterRegisterView,
    StudentRegisterView,
    TokenRefreshDocView,
)

urlpatterns = [
    path('register/student/', StudentRegisterView.as_view(), name='register-student'),
    path('register/porter/', PorterRegisterView.as_view(), name='register-porter'),
    path('login/', LoginView.as_view(), name='login'),
    path('token/refresh/', TokenRefreshDocView.as_view(), name='token-refresh'),
    path('me/', MeView.as_view(), name='me'),
    path('logout/', LogoutView.as_view(), name='logout'),
    path('change-password/', ChangePasswordView.as_view(), name='change-password'),
    path('porters/', PorterListView.as_view(), name='porter-list'),
    path('porter/<int:porter_id>/assign-hostel/', PorterAssignHostelView.as_view(), name='porter-assign-hostel'),
]