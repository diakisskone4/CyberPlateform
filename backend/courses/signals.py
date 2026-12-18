from django.db.models.signals import post_delete
from django.dispatch import receiver

from .models import Video
from .storage import delete_video_file


@receiver(post_delete, sender=Video)
def delete_stored_video_file(sender, instance, **kwargs):
    """Libère l'espace de stockage quand une vidéo est supprimée
    (y compris en cascade : chapitre, module ou certification supprimés)."""
    delete_video_file(instance.video_url)
