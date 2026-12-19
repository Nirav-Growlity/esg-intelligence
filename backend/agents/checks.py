from typing import Any

from django.conf import settings
from django.core.checks import CheckMessage, Error, Tags, register


@register(Tags.security, deploy=True)
def signing_key(**kwargs: Any) -> list[CheckMessage]:
    """Every process must sign agent ID tokens with one shared key (ADR 0025)."""
    if settings.DEBUG or settings.IDP_OIDC_PRIVATE_KEY:
        return []
    return [Error("AGENT_SIGNING_KEY is not set.", id="agents.E001")]
