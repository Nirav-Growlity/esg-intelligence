from django.db import migrations

from tenancy.rls import org_policies

# An override's site must belong to the override's org. Row security on org_id alone would let an
# org-A row point at an org-B site, so the database refuses it.
SAME_ORG = """
ALTER TABLE sites_fuel_cv_override
    ADD CONSTRAINT fuel_cv_override_site_same_org FOREIGN KEY (org_id, site_id)
        REFERENCES sites_site (org_id, id) ON DELETE CASCADE;
"""
DROP_SAME_ORG = """
ALTER TABLE sites_fuel_cv_override DROP CONSTRAINT fuel_cv_override_site_same_org;
"""


class Migration(migrations.Migration):
    dependencies = [
        ("sites", "0003_fuel_cv_override"),
        ("tenancy", "0001_scope_functions"),
    ]
    operations = [
        org_policies("sites_fuel_cv_override"),
        migrations.RunSQL(SAME_ORG, reverse_sql=DROP_SAME_ORG),
    ]
