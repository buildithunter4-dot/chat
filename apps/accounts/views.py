from rest_framework import generics, permissions, status
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework_simplejwt.tokens import RefreshToken
from rest_framework_simplejwt.views import TokenObtainPairView
from django.contrib.auth import get_user_model
from .serializers import RegisterSerializer, UserMeSerializer

User = get_user_model()

class LoginView(TokenObtainPairView):
    def post(self, request, *args, **kwargs):
        # Make username case-insensitive
        username = request.data.get('username', '')
        if username:
            try:
                user = User.objects.get(username__iexact=username)
                # Create a copy with corrected username
                data = request.data.copy()
                data['username'] = user.username
                request._full_data = data
            except User.DoesNotExist:
                pass
        return super().post(request, *args, **kwargs)

class RegisterView(generics.CreateAPIView):
    permission_classes = [permissions.AllowAny]
    serializer_class = RegisterSerializer

class MeView(generics.RetrieveUpdateAPIView):
    permission_classes = [permissions.IsAuthenticated]
    serializer_class = UserMeSerializer

    def get_object(self):
        return self.request.user

class LogoutView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def post(self, request):
        refresh = request.data.get("refresh")
        if not refresh:
            return Response({"detail": "refresh token required"}, status=status.HTTP_400_BAD_REQUEST)
        token = RefreshToken(refresh)
        token.blacklist()
        return Response(status=status.HTTP_204_NO_CONTENT)
