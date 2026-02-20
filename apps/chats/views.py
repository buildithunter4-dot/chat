from rest_framework import viewsets, permissions, status
from rest_framework.decorators import action
from rest_framework.response import Response
from django.db.models import Q

from .models import Conversation, Membership, Message
from .serializers import ConversationSerializer, MessageSerializer
from .services import get_or_create_dm, create_group, send_message, bump_receipt
from apps.files.models import Attachment
from apps.files.tasks import generate_thumbnail

class ConversationViewSet(viewsets.ModelViewSet):
    permission_classes = [permissions.IsAuthenticated]
    serializer_class = ConversationSerializer

    def get_queryset(self):
        return Conversation.objects.filter(memberships__user=self.request.user, memberships__is_active=True).distinct()

    @action(detail=False, methods=["post"], url_path="dm")
    def create_dm(self, request):
        user_id = request.data.get("user_id")
        if not user_id:
            return Response({"detail": "user_id required"}, status=400)
        conv, created = get_or_create_dm(request.user, type(request.user).objects.get(id=user_id))
        return Response(ConversationSerializer(conv).data, status=201 if created else 200)

    @action(detail=False, methods=["post"], url_path="groups")
    def create_group(self, request):
        title = request.data.get("title","")
        member_ids = request.data.get("member_ids", [])
        conv = create_group(title=title, creator=request.user, member_ids=member_ids)
        return Response(ConversationSerializer(conv).data, status=201)

    @action(detail=True, methods=["get", "post"], url_path="messages")
    def messages(self, request, pk=None):
        conv = self.get_object()
        
        if request.method == "GET":
            qs = Message.objects.filter(conversation=conv).select_related("sender").prefetch_related("attachments").order_by("-created_at")
            limit = int(request.query_params.get("limit", 50))
            qs = qs[:limit]
            data = MessageSerializer(list(reversed(list(qs))), many=True).data
            return Response({"results": data, "next": None})
        
        # POST
        body = request.data.get("body","")
        client_msg_id = request.data.get("client_msg_id","")
        msg, _ = send_message(conversation=conv, sender=request.user, body=body, client_msg_id=client_msg_id)
        return Response(MessageSerializer(msg).data, status=201)

    @action(detail=True, methods=["post"], url_path="messages-with-attachment")
    def create_message_with_attachment(self, request, pk=None):
        conv = self.get_object()
        up = request.FILES.get("file")
        if not up:
            return Response({"detail":"file required"}, status=400)

        body = request.data.get("body","")
        client_msg_id = request.data.get("client_msg_id","")
        msg, _ = send_message(conversation=conv, sender=request.user, body=body, client_msg_id=client_msg_id, kind=Message.Kind.FILE)

        att = Attachment.objects.create(
            message=msg,
            uploader=request.user,
            file=up,
            original_name=up.name,
            size=up.size,
            content_type=getattr(up, "content_type", "") or "",
            is_scanned=False,
            scan_result="pending",
        )

        # thumbnail async (if image)
        if att.content_type.startswith("image/"):
            generate_thumbnail.delay(str(att.id))

        return Response(MessageSerializer(msg).data, status=201)

class MessageReceiptViewSet(viewsets.ViewSet):
    permission_classes = [permissions.IsAuthenticated]

    @action(detail=True, methods=["post"], url_path="delivered")
    def delivered(self, request, pk=None):
        msg = Message.objects.select_related("conversation").get(id=pk)
        bump_receipt(message=msg, user=request.user, status="delivered")
        return Response(status=204)

    @action(detail=True, methods=["post"], url_path="read")
    def read(self, request, pk=None):
        msg = Message.objects.select_related("conversation").get(id=pk)
        bump_receipt(message=msg, user=request.user, status="read")
        return Response(status=204)
