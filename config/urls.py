from django.contrib import admin
from django.urls import path, include
from django.conf import settings
from django.conf.urls.static import static
from django.contrib.staticfiles.urls import staticfiles_urlpatterns
from rest_framework.routers import DefaultRouter
from apps.chats.views import ConversationViewSet, MessageReceiptViewSet
from apps.files.views import AttachmentViewSet
from django.http import FileResponse, Http404
from pathlib import Path
import mimetypes

def frontend(request):
    index_path = Path(settings.BASE_DIR) / "static" / "index.html"
    return FileResponse(open(index_path, "rb"), content_type="text/html")

def serve_static(request, path):
    file_path = Path(settings.BASE_DIR) / "static" / path
    if not file_path.exists() or not file_path.is_file():
        raise Http404()
    content_type, _ = mimetypes.guess_type(str(file_path))
    return FileResponse(open(file_path, "rb"), content_type=content_type or "application/octet-stream")

router = DefaultRouter()
router.register(r"conversations", ConversationViewSet, basename="conversation")
router.register(r"receipts", MessageReceiptViewSet, basename="receipt")
router.register(r"attachments", AttachmentViewSet, basename="attachment")

urlpatterns = [
    path("", frontend),
    path("static/<path:path>", serve_static),
    path("admin/", admin.site.urls),
    path("api/health/", include("apps.common_urls")),
    path("api/auth/", include("apps.accounts.urls")),
    path("api/", include(router.urls)),
]

urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
urlpatterns += static(settings.STATIC_URL, document_root=settings.BASE_DIR / "static")
