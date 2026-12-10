from django.conf import settings
from django.contrib.auth import authenticate, get_user_model
from drf_spectacular.utils import extend_schema
from rest_framework import status
from rest_framework.exceptions import AuthenticationFailed, NotFound, ValidationError
from rest_framework.generics import RetrieveUpdateAPIView
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework_simplejwt.authentication import JWTAuthentication
from rest_framework_simplejwt.exceptions import TokenError
from rest_framework_simplejwt.serializers import TokenRefreshSerializer
from rest_framework_simplejwt.tokens import RefreshToken

from apps.core.exceptions import error_response
from apps.organizations import services as org_services

from . import serializers as s
from . import services
from .throttles import AuthRateThrottle
from .tokens import clear_refresh_cookie, issue_tokens, set_refresh_cookie

User = get_user_model()


def _session_response(user, http_status=status.HTTP_200_OK) -> Response:
    access, refresh = issue_tokens(user)
    response = Response({"access": access, "user": s.MeSerializer(user).data}, status=http_status)
    set_refresh_cookie(response, refresh)
    return response


class _NoAuthView(APIView):
    """Endpoints that must not read the Authorization header. Still answer 401 (not 403) on auth failures."""

    permission_classes = [AllowAny]
    authentication_classes: list = []

    def get_authenticate_header(self, request):
        return 'Bearer realm="api"'


class PublicAuthView(_NoAuthView):
    throttle_classes = [AuthRateThrottle]


class RegisterView(PublicAuthView):
    """Register a new company: creates the user, the organization and an OWNER membership."""

    @extend_schema(request=s.RegisterSerializer, responses={201: s.AccessTokenSerializer})
    def post(self, request):
        serializer = s.RegisterSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user, _ = services.register_company(**serializer.validated_data)
        return _session_response(user, status.HTTP_201_CREATED)


class LoginView(PublicAuthView):
    @extend_schema(request=s.LoginSerializer, responses={200: s.AccessTokenSerializer})
    def post(self, request):
        serializer = s.LoginSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = authenticate(
            request, email=serializer.validated_data["email"].lower(), password=serializer.validated_data["password"]
        )
        if user is None:
            raise AuthenticationFailed("Неверный email или пароль.", code="invalid_credentials")
        return _session_response(user)


class RefreshView(_NoAuthView):
    """Rotate the refresh cookie and return a new access token."""

    @extend_schema(request=None, responses={200: s.AccessTokenSerializer})
    def post(self, request):
        raw = request.COOKIES.get(settings.JWT_REFRESH_COOKIE_NAME)
        if not raw:
            raise AuthenticationFailed("Сессия истекла. Войдите снова.", code="no_refresh_token")
        serializer = TokenRefreshSerializer(data={"refresh": raw})
        try:
            serializer.is_valid(raise_exception=True)
            user_id = RefreshToken(serializer.validated_data["refresh"])[settings.SIMPLE_JWT["USER_ID_CLAIM"]]
        except (TokenError, ValidationError, AuthenticationFailed, KeyError):
            response = error_response("session_expired", "Сессия истекла. Войдите снова.", status.HTTP_401_UNAUTHORIZED)
            clear_refresh_cookie(response)
            return response
        user = User.objects.filter(pk=user_id, is_active=True).first()
        if user is None:
            raise AuthenticationFailed("Пользователь заблокирован.", code="user_inactive")
        response = Response({"access": serializer.validated_data["access"], "user": s.MeSerializer(user).data})
        set_refresh_cookie(response, serializer.validated_data["refresh"])
        return response


class LogoutView(_NoAuthView):
    @extend_schema(request=None, responses={204: None})
    def post(self, request):
        raw = request.COOKIES.get(settings.JWT_REFRESH_COOKIE_NAME)
        if raw:
            try:
                RefreshToken(raw).blacklist()
            except TokenError:
                pass  # already invalid — nothing to revoke
        response = Response(status=status.HTTP_204_NO_CONTENT)
        clear_refresh_cookie(response)
        return response


class MeView(RetrieveUpdateAPIView):
    serializer_class = s.MeSerializer
    permission_classes = [IsAuthenticated]
    http_method_names = ["get", "patch"]

    def get_object(self):
        return self.request.user


class ChangePasswordView(APIView):
    permission_classes = [IsAuthenticated]
    throttle_classes = [AuthRateThrottle]

    @extend_schema(request=s.ChangePasswordSerializer, responses={200: s.AccessTokenSerializer})
    def post(self, request):
        serializer = s.ChangePasswordSerializer(data=request.data, context={"request": request})
        serializer.is_valid(raise_exception=True)
        request.user.set_password(serializer.validated_data["new_password"])
        request.user.save(update_fields=["password"])
        services.revoke_all_refresh_tokens(request.user)
        return _session_response(request.user)  # this device stays logged in, others are logged out


class ForgotPasswordView(PublicAuthView):
    @extend_schema(request=s.ForgotPasswordSerializer, responses={202: None})
    def post(self, request):
        serializer = s.ForgotPasswordSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        services.send_password_reset(serializer.validated_data["email"])
        return Response(status=status.HTTP_202_ACCEPTED)


class ResetPasswordView(PublicAuthView):
    @extend_schema(request=s.ResetPasswordSerializer, responses={204: None})
    def post(self, request):
        serializer = s.ResetPasswordSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        services.reset_password(**serializer.validated_data)
        return Response(status=status.HTTP_204_NO_CONTENT)


class InvitationAcceptView(APIView):
    """GET: public invitation info. POST: accept — new users set a password; existing users must be logged in."""

    permission_classes = [AllowAny]
    authentication_classes = [JWTAuthentication]
    throttle_classes = [AuthRateThrottle]

    def _invitation(self, token):
        invitation = org_services.get_open_invitation(token)
        if invitation is None:
            raise NotFound("Приглашение не найдено или устарело.")
        return invitation

    @extend_schema(responses=s.InvitationPublicSerializer)
    def get(self, request, token):
        invitation = self._invitation(token)
        invitation.user_exists = User.objects.filter(email__iexact=invitation.email).exists()
        return Response(s.InvitationPublicSerializer(invitation).data)

    @extend_schema(request=s.AcceptInvitationSerializer, responses={200: s.AccessTokenSerializer})
    def post(self, request, token):
        invitation = self._invitation(token)
        serializer = s.AcceptInvitationSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        existing = User.objects.filter(email__iexact=invitation.email).first()

        if existing is not None:
            if not request.user.is_authenticated or request.user.pk != existing.pk:
                raise ValidationError(
                    {"detail": "Войдите в аккаунт с этим email, чтобы принять приглашение."}, code="login_required"
                )
            user = existing
        else:
            user = services.create_invited_user(
                email=invitation.email,
                password=serializer.validated_data.get("password", ""),
                full_name=serializer.validated_data.get("full_name", ""),
            )
        org_services.accept_invitation(invitation=invitation, user=user)
        return _session_response(user)
