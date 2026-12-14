from django.db import migrations

# Policies read the request's scope through these, so a missing or blank setting means NULL
# (sees nothing) instead of an error.
FUNCTIONS = """
CREATE FUNCTION app_scope() RETURNS text LANGUAGE sql STABLE AS
$$ SELECT coalesce(nullif(current_setting('app.scope', true), ''), 'none') $$;
CREATE FUNCTION app_org_id() RETURNS uuid LANGUAGE sql STABLE AS
$$ SELECT nullif(current_setting('app.org_id', true), '')::uuid $$;
CREATE FUNCTION app_user_id() RETURNS uuid LANGUAGE sql STABLE AS
$$ SELECT nullif(current_setting('app.user_id', true), '')::uuid $$;
CREATE FUNCTION app_impersonator_id() RETURNS uuid LANGUAGE sql STABLE AS
$$ SELECT nullif(current_setting('app.impersonator_id', true), '')::uuid $$;
CREATE FUNCTION app_actor_kind() RETURNS text LANGUAGE sql STABLE AS
$$ SELECT coalesce(nullif(current_setting('app.actor_kind', true), ''), 'anonymous') $$;
CREATE FUNCTION app_request_id() RETURNS text LANGUAGE sql STABLE AS
$$ SELECT nullif(current_setting('app.request_id', true), '') $$;
"""

DROP = """
DROP FUNCTION app_scope(); DROP FUNCTION app_org_id(); DROP FUNCTION app_user_id();
DROP FUNCTION app_impersonator_id(); DROP FUNCTION app_actor_kind(); DROP FUNCTION app_request_id();
"""


class Migration(migrations.Migration):
    initial = True
    dependencies: list[tuple[str, str]] = []
    operations = [migrations.RunSQL(FUNCTIONS, reverse_sql=DROP)]
