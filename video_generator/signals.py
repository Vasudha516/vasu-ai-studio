from django.db.models.signals import post_delete
from django.dispatch import receiver

from .models import Asset


@receiver(post_delete, sender=Asset)
def delete_asset_file(sender, instance, **kwargs):
    """Remove the file from disk when an Asset row is deleted (also on user/cascade deletes)."""
    if instance.file:
        try:
            instance.file.storage.delete(instance.file.name)
        except Exception:  # pragma: no cover - never block a delete on cleanup
            pass
