from urllib.parse import parse_qs
from django.contrib.auth.models import AnonymousUser
from channels.db import database_sync_to_async
from rest_framework_simplejwt.authentication import JWTAuthentication

@database_sync_to_async
def get_user_from_token(token: str):
    jwt_auth = JWTAuthentication()
    validated = jwt_auth.get_validated_token(token)
    return jwt_auth.get_user(validated)

class JwtAuthMiddleware:
    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        scope["user"] = AnonymousUser()
        query = parse_qs(scope.get("query_string", b"").decode())
        token = None

        # Authorization: Bearer <token>
        for name, value in scope.get("headers", []):
            if name == b"authorization" and value.lower().startswith(b"bearer "):
                token = value.split(b" ", 1)[1].decode()

        token = token or (query.get("token", [None])[0])

        if token:
            try:
                scope["user"] = await get_user_from_token(token)
            except Exception as e:
                print(f"WebSocket auth error: {e}")
                scope["user"] = AnonymousUser()

        return await self.app(scope, receive, send)
