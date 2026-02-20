from rest_framework import serializers
from .models import Conversation, Message, Membership, Receipt
from django.contrib.auth import get_user_model
from apps.files.models import Attachment

User = get_user_model()

class UserMiniSerializer(serializers.ModelSerializer):
    class Meta:
        model = User
        fields = ["id","username","avatar"]

class ConversationSerializer(serializers.ModelSerializer):
    class Meta:
        model = Conversation
        fields = ["id","type","title","created_by","created_at","last_message_at","last_message_id"]
        read_only_fields = ["created_by","created_at","last_message_at","last_message_id"]

class MembershipSerializer(serializers.ModelSerializer):
    user = UserMiniSerializer(read_only=True)
    class Meta:
        model = Membership
        fields = ["user","role","joined_at","is_active"]

class AttachmentSerializer(serializers.ModelSerializer):
    class Meta:
        model = Attachment
        fields = ["id","original_name","size","content_type","thumbnail","scan_result","is_scanned","created_at"]

class MessageSerializer(serializers.ModelSerializer):
    sender = UserMiniSerializer(read_only=True)
    attachments = AttachmentSerializer(many=True, read_only=True)
    class Meta:
        model = Message
        fields = ["id","conversation","sender","kind","body","created_at","client_msg_id","attachments"]
        read_only_fields = ["id","created_at","sender"]

class ReceiptSerializer(serializers.ModelSerializer):
    class Meta:
        model = Receipt
        fields = ["id","message","user","status","delivered_at","read_at"]
        read_only_fields = ["id","delivered_at","read_at"]
