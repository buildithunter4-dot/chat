from rest_framework import serializers
from .models import Attachment

class AttachmentSerializer(serializers.ModelSerializer):
    class Meta:
        model = Attachment
        fields = ["id","message","uploader","original_name","size","content_type","thumbnail","scan_result","is_scanned","created_at"]
        read_only_fields = ["id","uploader","thumbnail","created_at","scan_result","is_scanned"]
