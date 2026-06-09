from rest_framework.permissions import BasePermission

from accounts.models import Role


class IsStudent(BasePermission):
    message = 'Student access required.'

    def has_permission(self, request, view):
        return (
            request.user
            and request.user.is_authenticated
            and request.user.role == Role.STUDENT
        )


class IsPorter(BasePermission):
    message = 'Porter access required.'

    def has_permission(self, request, view):
        return (
            request.user
            and request.user.is_authenticated
            and request.user.role == Role.PORTER
        )


class IsAdminUser(BasePermission):
    message = 'Admin access required.'

    def has_permission(self, request, view):
        return (
            request.user
            and request.user.is_authenticated
            and request.user.role == Role.ADMIN
        )
