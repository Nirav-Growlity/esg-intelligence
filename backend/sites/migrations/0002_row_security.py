from django.db import migrations

from tenancy.rls import org_policies

# An assignment's user and site must belong to the assignment's org. Row security on org_id
# alone would let an org-A row point at an org-B site, so the database refuses it.
SAME_ORG = """
ALTER TABLE sites_assignment
    ADD CONSTRAINT site_assignment_site_same_org FOREIGN KEY (org_id, site_id)
        REFERENCES sites_site (org_id, id) ON DELETE CASCADE,
    ADD CONSTRAINT site_assignment_user_same_org FOREIGN KEY (org_id, user_id)
        REFERENCES accounts_user (org_id, id) ON DELETE CASCADE;
"""
DROP_SAME_ORG = """
ALTER TABLE sites_assignment
    DROP CONSTRAINT site_assignment_site_same_org,
    DROP CONSTRAINT site_assignment_user_same_org;
"""


class Migration(migrations.Migration):
    dependencies = [
        ("sites", "0001_initial"),
        ("accounts", "0002_row_security"),
        ("tenancy", "0001_scope_functions"),
    ]
    operations = [
        org_policies("sites_site"),
        org_policies("sites_assignment"),
        migrations.RunSQL(SAME_ORG, reverse_sql=DROP_SAME_ORG),
    ]
