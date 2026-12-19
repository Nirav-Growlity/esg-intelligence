from django.db import migrations

FUNCTION = """
CREATE FUNCTION app_agent_client_id() RETURNS text LANGUAGE sql STABLE AS
$$ SELECT nullif(current_setting('app.agent_client_id', true), '') $$;
"""


class Migration(migrations.Migration):
    dependencies = [("tenancy", "0001_scope_functions")]
    operations = [
        migrations.RunSQL(FUNCTION, reverse_sql="DROP FUNCTION app_agent_client_id();")
    ]
