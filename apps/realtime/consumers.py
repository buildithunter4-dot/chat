from channels.generic.websocket import AsyncJsonWebsocketConsumer
from django.utils import timezone
from channels.db import database_sync_to_async

from apps.chats.models import Membership

class ChatConsumer(AsyncJsonWebsocketConsumer):
    async def connect(self):
        user = self.scope.get("user")
        if not user or user.is_anonymous:
            await self.close(code=4401)
            return
        self.user = user

        await self.channel_layer.group_add(f"user_{user.id}", self.channel_name)

        conv_ids = await self._conversation_ids(user.id)
        for cid in conv_ids:
            await self.channel_layer.group_add(f"conv_{cid}", self.channel_name)

        await self.accept()

        # best-effort presence event (broadcast to user's groups later)
        await self.send_json({"type":"presence","data":{"user_id": user.id, "status":"online", "last_seen": None}, "ts": timezone.now().isoformat()})

    async def disconnect(self, code):
        if getattr(self, "user", None):
            # best-effort
            pass

    async def receive_json(self, content, **kwargs):
        t = content.get("type")
        data = content.get("data", {})

        if t == "typing":
            conv_id = data.get("conversation_id")
            if conv_id:
                await self.channel_layer.group_send(
                    f"conv_{conv_id}",
                    {"type": "chat.event", "event": "typing_indicator",
                     "data": {"conversation_id": conv_id, "user_id": self.user.id, "is_typing": bool(data.get("is_typing"))}},
                )

    async def chat_event(self, event):
        await self.send_json({"type": event["event"], "data": event["data"], "ts": timezone.now().isoformat()})

    @database_sync_to_async
    def _conversation_ids(self, user_id: int):
        return list(Membership.objects.filter(user_id=user_id, is_active=True).values_list("conversation_id", flat=True))
