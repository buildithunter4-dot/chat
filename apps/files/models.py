import uuid
from django.conf import settings
from django.db import models

User = settings.AUTH_USER_MODEL

class Attachment(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    message = models.ForeignKey("chats.Message", on_delete=models.CASCADE, related_name="attachments")
    uploader = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, related_name="attachments")
    file = models.FileField(upload_to="attachments/%Y/%m/%d/")
    original_name = models.CharField(max_length=255)
    size = models.BigIntegerField()
    content_type = models.CharField(max_length=127, blank=True)

    is_scanned = models.BooleanField(default=False)
    scan_result = models.CharField(max_length=32, default="pending")  # pending/clean/blocked
    thumbnail = models.ImageField(upload_to="thumbnails/%Y/%m/%d/", null=True, blank=True)

    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        indexes = [
            models.Index(fields=["message"]),
            models.Index(fields=["uploader", "-created_at"]),
        ]
