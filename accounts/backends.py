from django.contrib.auth.backends import ModelBackend

from accounts.models import CustomUser


class EmailBackend(ModelBackend):
    """Authenticate using email (case-insensitive)."""

    def authenticate(self, request, username=None, password=None, **kwargs):
        email = username or kwargs.get(CustomUser.USERNAME_FIELD)
        if email is None or password is None:
            return None

        try:
            user = CustomUser.objects.get(email__iexact=email.strip())
        except CustomUser.DoesNotExist:
            return None

        if user.check_password(password) and self.user_can_authenticate(user):
            return user
        return None
