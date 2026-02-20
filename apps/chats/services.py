from django.db import transaction
from django.utils import timezone
from asgiref.sync import async_to_sync
from channels.layers import get_channel_layer

from .models import Conversation, Membership, Message, Receipt
from apps.audit.models import AuditLog

@transaction.atomic
def get_or_create_dm(user1, user2):
    # deterministic ordering
    a, b = sorted([user1.id, user2.id])
    # find existing DM by memberships intersection
    qs = Conversation.objects.filter(type=Conversation.Type.DM, memberships__user_id=a).filter(memberships__user_id=b).distinct()
    conv = qs.first()
    if conv:
        return conv, False
    conv = Conversation.objects.create(type=Conversation.Type.DM, created_by=user1)
    Membership.objects.bulk_create([
        Membership(conversation=conv, user=user1, role=Membership.Role.MEMBER),
        Membership(conversation=conv, user=user2, role=Membership.Role.MEMBER),
    ])
    return conv, True

@transaction.atomic
def create_group(*, title: str, creator, member_ids: list[int]):
    conv = Conversation.objects.create(type=Conversation.Type.GROUP, title=title, created_by=creator)
    Membership.objects.create(conversation=conv, user=creator, role=Membership.Role.ADMIN)
    for uid in set(member_ids):
        if uid != creator.id:
            Membership.objects.create(conversation=conv, user_id=uid, role=Membership.Role.MEMBER)
    return conv

@transaction.atomic
def send_message(*, conversation: Conversation, sender, body: str, client_msg_id: str = "", kind: str = Message.Kind.TEXT):
    if not Membership.objects.filter(conversation=conversation, user=sender, is_active=True).exists():
        raise PermissionError("Not a member")

    if client_msg_id:
        existing = Message.objects.filter(conversation=conversation, sender=sender, client_msg_id=client_msg_id).first()
        if existing:
            return existing, False

    msg = Message.objects.create(conversation=conversation, sender=sender, body=body, client_msg_id=client_msg_id, kind=kind)

    member_ids = list(Membership.objects.filter(conversation=conversation, is_active=True).values_list("user_id", flat=True))
    Receipt.objects.bulk_create(
        [Receipt(message=msg, user_id=uid, status=Receipt.Status.SENT) for uid in member_ids if uid != sender.id],
        ignore_conflicts=True,
    )

    Conversation.objects.filter(id=conversation.id).update(
        last_message_at=timezone.now(),
        last_message_id=msg.id,
    )

    AuditLog.objects.create(
        actor=sender,
        action="message.sent",
        object_type="Message",
        object_id=str(msg.id),
        meta={"conversation_id": str(conversation.id)},
    )

    channel_layer = get_channel_layer()
    async_to_sync(channel_layer.group_send)(
        f"conv_{conversation.id}",
        {
            "type": "chat.event",
            "event": "new_message",
            "data": {
                "conversation_id": str(conversation.id),
                "message": {
                    "id": str(msg.id),
                    "sender": {"id": sender.id, "username": sender.username},
                    "kind": msg.kind,
                    "body": msg.body,
                    "created_at": msg.created_at.isoformat(),
                },
            },
        },
    )
    return msg, True

@transaction.atomic
def bump_receipt(*, message: Message, user, status: str):
    rec, _ = Receipt.objects.get_or_create(message=message, user=user, defaults={"status": Receipt.Status.SENT})
    rec.bump(status)

    AuditLog.objects.create(
        actor=user,
        action=f"receipt.{status}",
        object_type="Message",
        object_id=str(message.id),
        meta={"conversation_id": str(message.conversation_id)},
    )

    channel_layer = get_channel_layer()
    async_to_sync(channel_layer.group_send)(
        f"conv_{message.conversation_id}",
        {
            "type": "chat.event",
            "event": f"message_{status}",
            "data": {
                "message_id": str(message.id),
                "user_id": user.id,
                f"{status}_at": (rec.read_at or rec.delivered_at).isoformat() if (rec.read_at or rec.delivered_at) else None,
                "conversation_id": str(message.conversation_id),
            },
        },
    )
