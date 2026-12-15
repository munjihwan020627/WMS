import json
import logging

from django.contrib.auth.signals import user_logged_in, user_login_failed, user_logged_out
from django.db import transaction
from django.dispatch import receiver

from .models import SecurityEvent

logger = logging.getLogger("stockflow.audit")


def record(event, user=None, target_id=None):
    row = SecurityEvent.objects.create(event=event, actor_id=getattr(user, "pk", None),
                                       target_id=target_id)
    payload = json.dumps({
        "application": "stockflow", "event_id": row.pk, "action": event,
        "timestamp": row.created_at.isoformat(), "actor_id": row.actor_id,
        "target_id": target_id,
    })
    transaction.on_commit(lambda: logger.info(payload))


@receiver(user_login_failed)
def failed(**kwargs):
    record("login_failed")


@receiver(user_logged_in)
def signed_in(user, **kwargs):
    record("login_success", user)


@receiver(user_logged_out)
def signed_out(user, **kwargs):
    if user:
        record("logout", user)


def security_middleware(get_response):
    def middleware(request):
        response = get_response(request)
        match = request.resolver_match
        if match and match.url_name in {"edit_product", "movement", "delete_product"} and response.status_code == 404:
            record("product_unavailable", request.user)
        if response.status_code == 403:
            record("access_denied", request.user)
        if request.user.is_authenticated:
            response["Cache-Control"] = "private, no-store"
        return response
    return middleware
