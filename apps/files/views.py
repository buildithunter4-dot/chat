from rest_framework import viewsets, permissions
from rest_framework.decorators import action
from rest_framework.response import Response
from django.http import FileResponse, Http404

from .models import Attachment
from .serializers import AttachmentSerializer
from apps.chats.models import Membership

class AttachmentViewSet(viewsets.ReadOnlyModelViewSet):
    permission_classes = [permissions.IsAuthenticated]
    serializer_class = AttachmentSerializer

    def get_queryset(self):
        # only attachments in conversations where user is a member
        return Attachment.objects.filter(message__conversation__memberships__user=self.request.user).distinct()

    @action(detail=True, methods=["get"], url_path="download")
    def download(self, request, pk=None):
        try:
            att = self.get_queryset().get(id=pk)
        except Attachment.DoesNotExist:
            raise Http404
        # MVP: allow download even if scan pending; for stricter: require scan_result == "clean"
        resp = FileResponse(att.file.open("rb"), as_attachment=True, filename=att.original_name)
        return resp
