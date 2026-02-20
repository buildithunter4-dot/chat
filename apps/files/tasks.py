from celery import shared_task
from django.core.files.base import ContentFile
from PIL import Image
import io

from .models import Attachment

@shared_task(bind=True, max_retries=3, default_retry_delay=10)
def generate_thumbnail(self, attachment_id: str):
    att = Attachment.objects.get(id=attachment_id)
    if not (att.content_type or "").startswith("image/"):
        return
    with att.file.open("rb") as f:
        img = Image.open(f)
        img.thumbnail((512, 512))
        buf = io.BytesIO()
        img.convert("RGB").save(buf, format="JPEG", quality=85)
        att.thumbnail.save(f"{att.id}.jpg", ContentFile(buf.getvalue()), save=True)

@shared_task
def attachment_cleanup(days: int = 30):
    # placeholder
    return {"ok": True, "days": days}

@shared_task
def notification_placeholder(event: dict):
    # placeholder
    return {"ok": True, "event": event}
