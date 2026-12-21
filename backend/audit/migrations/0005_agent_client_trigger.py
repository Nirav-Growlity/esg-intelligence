from django.db import migrations

# Same as 0002, plus the agent's client from the scope.
FILL = """
CREATE OR REPLACE FUNCTION audit_fill_from_scope() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
  NEW.actor_id := app_user_id();
  NEW.actor_kind := app_actor_kind();
  NEW.impersonated_by := app_impersonator_id();
  NEW.agent_client_id := app_agent_client_id();
  NEW.org_id := app_org_id();
  NEW.request_id := coalesce(app_request_id(), '');
  NEW.action_at := now();
  RETURN NEW;
END $$;
"""

PREVIOUS = """
CREATE OR REPLACE FUNCTION audit_fill_from_scope() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
  NEW.actor_id := app_user_id();
  NEW.actor_kind := app_actor_kind();
  NEW.impersonated_by := app_impersonator_id();
  NEW.org_id := app_org_id();
  NEW.request_id := coalesce(app_request_id(), '');
  NEW.action_at := now();
  RETURN NEW;
END $$;
"""


class Migration(migrations.Migration):
    dependencies = [
        ("audit", "0004_agent_client"),
        ("tenancy", "0002_agent_client"),
    ]
    operations = [migrations.RunSQL(FILL, reverse_sql=PREVIOUS)]
