from django.core.management.base import BaseCommand
from django.utils import timezone

from bookings.models import HoldSession, HoldSessionStatus
from bookings.utils import expire_hold_session


class Command(BaseCommand):
    help = (
        'Expire active hold sessions past their expiry time. '
        'Paid members receive bookings; unpaid members are released.'
    )

    def handle(self, *args, **options):
        now = timezone.now()
        holds = HoldSession.objects.filter(
            status=HoldSessionStatus.ACTIVE,
            expires_at__lt=now,
        )
        count = 0
        for hold in holds:
            expire_hold_session(hold)
            count += 1
            self.stdout.write(self.style.SUCCESS(f'Expired hold: {hold.hold_code}'))

        self.stdout.write(self.style.SUCCESS(f'Expired {count} hold session(s).'))
