"""Seeds one pending agent proposal for the E2E_EMAIL user, and turns outside agents on for
their org, for agent-proposals.spec.ts. Seed the user first (seed-org-admin.py).

Run from backend/ with the dev.env variables and E2E_EMAIL set:
    uv run python manage.py shell -c "$(cat ../frontend/e2e/seed-agent-proposal.py)"
Each run adds a proposal with a fresh summary, printed for the spec's E2E_PROPOSAL.
"""

import os
import uuid
from datetime import timedelta

from django.db import transaction
from django.utils import timezone

from accounts.models import User
from agents.models import AgentAccess, PendingAction
from tenancy.scope import Scope, scoped

email = os.environ["E2E_EMAIL"]

with transaction.atomic(), scoped(Scope(kind="platform")):
    user = User.objects.get(email__iexact=email)

summary = f"e2e-{uuid.uuid4().hex[:8]}"
with transaction.atomic(), scoped(Scope(kind="org", org_id=user.org_id, actor_kind="system")):
    AgentAccess.objects.update_or_create(org_id=user.org_id, defaults={"enabled": True})
    PendingAction.objects.create(
        org_id=user.org_id,
        operation="ghg.skip_entry",
        input={},
        preview={},
        summary=summary,
        question_code="Q1",
        on_behalf_of=user,
        agent_client_id="https://agent.example/client.json",
        agent_name="E2E Agent",
        idempotency_key=uuid.uuid4().hex,
        input_hash="0" * 64,
        expires_at=timezone.now() + timedelta(days=7),
    )
    print(summary)
