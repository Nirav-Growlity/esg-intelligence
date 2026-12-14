from django.db import migrations

from tenancy.rls import policies

# The trigger writes the actor, org and request from the scope, so a writer cannot claim to be
# someone else or file a row under another org; UPDATE, DELETE and TRUNCATE always fail.
TRIGGERS = """
CREATE FUNCTION audit_fill_from_scope() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
  NEW.actor_id := app_user_id();
  NEW.actor_kind := app_actor_kind();
  NEW.impersonated_by := app_impersonator_id();
  NEW.org_id := app_org_id();
  NEW.request_id := coalesce(app_request_id(), '');
  NEW.action_at := now();
  RETURN NEW;
END $$;
CREATE TRIGGER audit_fill_from_scope BEFORE INSERT ON audit_log
  FOR EACH ROW EXECUTE FUNCTION audit_fill_from_scope();

CREATE FUNCTION audit_refuse_change() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
  RAISE EXCEPTION 'audit_log is append-only' USING ERRCODE = 'insufficient_privilege';
END $$;
CREATE TRIGGER audit_refuse_change BEFORE UPDATE OR DELETE ON audit_log
  FOR EACH ROW EXECUTE FUNCTION audit_refuse_change();
CREATE TRIGGER audit_refuse_truncate BEFORE TRUNCATE ON audit_log
  FOR EACH STATEMENT EXECUTE FUNCTION audit_refuse_change();
"""

DROP_TRIGGERS = """
DROP TRIGGER audit_refuse_truncate ON audit_log;
DROP TRIGGER audit_refuse_change ON audit_log;
DROP TRIGGER audit_fill_from_scope ON audit_log;
DROP FUNCTION audit_refuse_change();
DROP FUNCTION audit_fill_from_scope();
"""

VIA_USER = "EXISTS (SELECT 1 FROM accounts_user u WHERE u.id = user_id)"


class Migration(migrations.Migration):
    dependencies = [
        ("audit", "0001_initial"),
        ("tenancy", "0001_scope_functions"),
        ("accounts", "0002_row_security"),
    ]
    operations = [
        migrations.RunSQL(TRIGGERS, reverse_sql=DROP_TRIGGERS),
        policies(
            "audit_log",
            {
                # Sign-in events of unknown emails and staff-only accounts have no org; the
                # auth scope that writes them must read them back (INSERT ... RETURNING).
                "tenant_read": (
                    "FOR SELECT USING (org_id = app_org_id() OR app_scope() = 'platform'"
                    " OR (org_id IS NULL AND app_scope() = 'auth'))"
                ),
                "tenant_insert": "FOR INSERT WITH CHECK (org_id IS NOT DISTINCT FROM app_org_id())",
            },
        ),
        policies(
            "audit_login_log",
            {"identity_all": f"FOR ALL USING ({VIA_USER}) WITH CHECK ({VIA_USER})"},
        ),
    ]
