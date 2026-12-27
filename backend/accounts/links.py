"""One-time links used both to activate an account and to reset a password."""
from django.conf import settings
from django.contrib.auth.tokens import default_token_generator
from django.core.mail import send_mail
from django.utils.encoding import force_bytes, force_str
from django.utils.http import urlsafe_base64_decode, urlsafe_base64_encode

from .models import User


def build_link(user):
    uid = urlsafe_base64_encode(force_bytes(user.pk))
    # The fragment is never sent to a server, so the token stays out of access logs and Referer headers.
    return f"{settings.PUBLIC_BASE_URL}/activate#uid={uid}&token={default_token_generator.make_token(user)}"


def resolve(uid, token):
    """Return the user a link belongs to, or None when it is wrong, used or expired."""
    try:
        user = User.objects.get(pk=force_str(urlsafe_base64_decode(uid)))
    except (ValueError, OverflowError, User.DoesNotExist):
        return None
    if user.status == User.Status.SUSPENDED or not default_token_generator.check_token(user, token):
        return None
    return user


def send_link(user):
    pending = user.status == User.Status.PENDING
    send_mail(
        subject="Activate your CertiChain account" if pending else "Reset your CertiChain password",
        message=(
            f"Hello {user.get_full_name() or user.username},\n\n"
            f"Open this link to {'choose a password and activate your account' if pending else 'choose a new password'}:\n"
            f"{build_link(user)}\n\nThe link works once and expires after three days. "
            "If you did not expect this message, you can ignore it."
        ),
        from_email=None,
        recipient_list=[user.email],
    )
