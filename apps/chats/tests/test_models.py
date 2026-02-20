from django.test import TestCase
from django.contrib.auth import get_user_model
from apps.chats.models import Conversation, Membership

User = get_user_model()

class ChatModelTests(TestCase):
    def test_create_conversation(self):
        u1 = User.objects.create_user(username="a", password="pass12345")
        conv = Conversation.objects.create(type=Conversation.Type.DM, created_by=u1)
        Membership.objects.create(conversation=conv, user=u1)
        self.assertEqual(conv.type, "dm")
