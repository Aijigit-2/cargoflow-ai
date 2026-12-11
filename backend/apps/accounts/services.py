from django.conf import settings
from django.contrib.auth import get_user_model
from django.contrib.auth.tokens import default_token_generator
from django.core.mail import send_mail
from django.db import transaction
from django.utils.encoding import force_bytes, force_str
from django.utils.http import urlsafe_base64_decode, urlsafe_base64_encode
from rest_framework.exceptions import ValidationError

from apps.organizations.services import create_organization_with_owner

User = get_user_model()


@transaction.atomic
def register_company(*, email, password, full_name, organization_name, country):
    if User.objects.filter(email__iexact=email).exists():
        raise ValidationError({"email": "Пользователь с таким email уже существует."}, code="email_taken")
    user = User.objects.create_user(email=email, password=password, full_name=full_name)
    organization = create_organization_with_owner(owner=user, name=organization_name, country=country)
    return user, organization


def send_password_reset(email: str) -> None:
    """Always silent about whether the email exists (no account enumeration)."""
    user = User.objects.filter(email__iexact=email, is_active=True).first()
    if user is None:
        return
    uid = urlsafe_base64_encode(force_bytes(user.pk))
    token = default_token_generator.make_token(user)
    link = f"{settings.FRONTEND_URL.rstrip('/')}/reset-password?uid={uid}&token={token}"
    send_mail(
        subject="Сброс пароля — CargoFlow AI",
        message=(
            f"Чтобы задать новый пароль, откройте ссылку:\n{link}\n\nЕсли вы не запрашивали сброс, игнорируйте письмо."
        ),
        from_email=None,
        recipient_list=[user.email],
    )


def reset_password(*, uid: str, token: str, new_password: str) -> None:
    try:
        user = User.objects.get(pk=force_str(urlsafe_base64_decode(uid)), is_active=True)
    except (User.DoesNotExist, ValueError, TypeError, OverflowError):
        user = None
    if user is None or not default_token_generator.check_token(user, token):
        raise ValidationError({"token": "Ссылка недействительна или устарела."}, code="invalid_token")
    user.set_password(new_password)
    user.save(update_fields=["password"])
    revoke_all_refresh_tokens(user)


def revoke_all_refresh_tokens(user) -> None:
    """Log the user out everywhere (used after a password change or reset)."""
    from rest_framework_simplejwt.token_blacklist.models import BlacklistedToken, OutstandingToken

    for token in OutstandingToken.objects.filter(user=user, blacklistedtoken__isnull=True):
        BlacklistedToken.objects.get_or_create(token=token)


def create_invited_user(*, email: str, password: str, full_name: str):
    from django.contrib.auth.password_validation import validate_password
    from django.core.exceptions import ValidationError as DjangoValidationError

    if not full_name.strip():
        raise ValidationError({"full_name": "Укажите имя."})
    try:
        validate_password(password, User(email=email, full_name=full_name))
    except DjangoValidationError as exc:
        raise ValidationError({"password": list(exc.messages)}) from exc
    return User.objects.create_user(email=email, password=password, full_name=full_name.strip())
