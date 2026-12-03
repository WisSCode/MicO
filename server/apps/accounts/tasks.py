from datetime import timedelta
from smtplib import SMTPException

from celery import shared_task
from django.conf import settings
from django.core.mail import send_mail
from django.core.management import call_command
from django.utils import timezone

from apps.accounts.models import User


@shared_task(  # type: ignore[untyped-decorator]
    autoretry_for=(SMTPException, OSError), retry_backoff=True, max_retries=5
)
def send_email(*, subject: str, body: str, recipient: str) -> None:
    send_mail(subject, body, None, [recipient])


@shared_task  # type: ignore[untyped-decorator]
def cleanup_accounts() -> None:
    """Borra tokens vencidos y registros que nunca se confirmaron."""
    call_command("flushexpiredtokens")
    cutoff = timezone.now() - timedelta(seconds=settings.PASSWORD_RESET_TIMEOUT)
    User.objects.filter(email_pending=True, created_at__lt=cutoff).delete()
