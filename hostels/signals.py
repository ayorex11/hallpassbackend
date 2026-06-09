from django.db.models.signals import post_save
from django.dispatch import receiver

from hostels.models import Bed


@receiver(post_save, sender=Bed)
def update_room_status_on_bed_change(sender, instance, **kwargs):
    instance.room.refresh_status()
