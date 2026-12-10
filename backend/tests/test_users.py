import pytest
from django.contrib.auth import get_user_model


@pytest.mark.django_db
def test_create_user_normalizes_email_and_hashes_password():
    user = get_user_model().objects.create_user(email="Owner@Example.COM", password="s3cure-passw0rd")
    assert user.email == "owner@example.com"
    assert user.password != "s3cure-passw0rd"
    assert user.check_password("s3cure-passw0rd")
    assert not user.is_staff


@pytest.mark.django_db
def test_create_superuser_flags():
    admin = get_user_model().objects.create_superuser(email="admin@example.com", password="x" * 12)
    assert admin.is_staff and admin.is_superuser


def test_email_required():
    with pytest.raises(ValueError):
        get_user_model().objects.create_user(email="", password="x")
