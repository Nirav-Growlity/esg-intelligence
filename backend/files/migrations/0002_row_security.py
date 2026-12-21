from django.db import migrations

from tenancy.rls import org_policies

# An upload's user must belong to the upload's org.
SAME_ORG = """
ALTER TABLE files_upload
    ADD CONSTRAINT files_upload_user_same_org FOREIGN KEY (org_id, user_id)
        REFERENCES accounts_user (org_id, id) ON DELETE CASCADE;
"""
DROP_SAME_ORG = "ALTER TABLE files_upload DROP CONSTRAINT files_upload_user_same_org;"


class Migration(migrations.Migration):
    dependencies = [
        ("files", "0001_initial"),
        ("tenancy", "0001_scope_functions"),
    ]
    operations = [
        org_policies("files_upload"),
        migrations.RunSQL(SAME_ORG, reverse_sql=DROP_SAME_ORG),
    ]
