from django.db import migrations

from tenancy.rls import policies

# Archiving (audit.md O10) moves a registered year of one org's rows from `audit_log` to
# `audit_log_archived`. Only the schema owner, in the archive scope, may read for it, copy and
# delete; the app role can set app.scope itself, so the scope alone proves nothing. Not
# SECURITY DEFINER, so current_user is whoever runs the statement. A row leaves `audit_log` only
# once its copy, inside a register row's window and of the same org, is in `audit_log_archived`.
FUNCTIONS = """
CREATE FUNCTION audit_archiving() RETURNS boolean LANGUAGE sql STABLE AS $$
  SELECT app_scope() = 'archive'
     AND current_user = (SELECT pg_get_userbyid(relowner) FROM pg_class
                         WHERE oid = 'audit_log'::regclass)
$$;

CREATE OR REPLACE FUNCTION audit_refuse_change() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
  -- Nested, not one AND: PL/pgSQL may evaluate OLD's columns on a table that lacks them.
  IF TG_OP = 'DELETE' AND TG_TABLE_NAME = 'audit_log' THEN
    IF audit_archiving() AND EXISTS (
         SELECT 1 FROM audit_log_archived a JOIN audit_log_archive r ON r.id = a.archive_id
         WHERE a.id = OLD.id
           AND r.org_id IS NOT DISTINCT FROM OLD.org_id
           AND OLD.action_at >= r.window_start AND OLD.action_at < r.window_end) THEN
      RETURN OLD;
    END IF;
  END IF;
  RAISE EXCEPTION '% is append-only', TG_TABLE_NAME USING ERRCODE = 'insufficient_privilege';
END $$;

CREATE TRIGGER audit_refuse_change BEFORE UPDATE OR DELETE ON audit_log_archived
  FOR EACH ROW EXECUTE FUNCTION audit_refuse_change();
CREATE TRIGGER audit_refuse_truncate BEFORE TRUNCATE ON audit_log_archived
  FOR EACH STATEMENT EXECUTE FUNCTION audit_refuse_change();
CREATE TRIGGER audit_refuse_change BEFORE UPDATE OR DELETE ON audit_log_archive
  FOR EACH ROW EXECUTE FUNCTION audit_refuse_change();
CREATE TRIGGER audit_refuse_truncate BEFORE TRUNCATE ON audit_log_archive
  FOR EACH STATEMENT EXECUTE FUNCTION audit_refuse_change();

CREATE POLICY archive_read ON audit_log FOR SELECT USING (audit_archiving());
CREATE POLICY archive_delete ON audit_log FOR DELETE USING (audit_archiving());
"""

PREVIOUS = """
DROP POLICY archive_delete ON audit_log;
DROP POLICY archive_read ON audit_log;
DROP TRIGGER audit_refuse_truncate ON audit_log_archive;
DROP TRIGGER audit_refuse_change ON audit_log_archive;
DROP TRIGGER audit_refuse_truncate ON audit_log_archived;
DROP TRIGGER audit_refuse_change ON audit_log_archived;

CREATE OR REPLACE FUNCTION audit_refuse_change() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
  RAISE EXCEPTION 'audit_log is append-only' USING ERRCODE = 'insufficient_privilege';
END $$;

DROP FUNCTION audit_archiving();
"""

# Archived rows and the register read like `audit_log`: the org's own, or every org's in
# platform scope. Only the archive command writes them.
ARCHIVED = {
    "tenant_read": (
        "FOR SELECT USING (org_id = app_org_id() OR app_scope() = 'platform'"
        " OR audit_archiving())"
    ),
    "archive_insert": "FOR INSERT WITH CHECK (audit_archiving())",
}


class Migration(migrations.Migration):
    dependencies = [("audit", "0005_archives")]
    operations = [
        migrations.RunSQL(FUNCTIONS, reverse_sql=PREVIOUS),
        policies("audit_log_archived", ARCHIVED),
        policies("audit_log_archive", ARCHIVED),
    ]
