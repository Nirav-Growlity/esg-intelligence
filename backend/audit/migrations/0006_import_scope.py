from django.db import migrations

# ADR 0026: rows imported from today's app keep their own actor, org, time and request. Only
# the table's owner (the role that runs migrations and the import) gets that, and only in the
# import scope; the app role can set app.scope itself, so the scope alone proves nothing. The
# owner is read from pg_class because its name comes from the environment. Not SECURITY
# DEFINER, so current_user is whoever inserts.
FILL = """
CREATE OR REPLACE FUNCTION audit_fill_from_scope() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
  IF app_scope() = 'import'
     AND current_user = (SELECT pg_get_userbyid(relowner) FROM pg_class WHERE oid = TG_RELID) THEN
    RETURN NEW;
  END IF;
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

# 0005_agent_client_trigger's version.
PREVIOUS = """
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


class Migration(migrations.Migration):
    dependencies = [("audit", "0005_agent_client_trigger")]
    operations = [migrations.RunSQL(FILL, reverse_sql=PREVIOUS)]
