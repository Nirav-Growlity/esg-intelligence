from django.db import migrations

from tenancy.rls import org_policies

# A site's operating figures must belong to the site's org. Row security on org_id alone would
# let an org-A row point at an org-B site, so the database refuses it.
SAME_ORG = """
ALTER TABLE intensity_site_metric
    ADD CONSTRAINT site_metric_site_same_org FOREIGN KEY (org_id, site_id)
        REFERENCES sites_site (org_id, id) ON DELETE CASCADE;
"""
DROP_SAME_ORG = """
ALTER TABLE intensity_site_metric DROP CONSTRAINT site_metric_site_same_org;
"""


class Migration(migrations.Migration):
    dependencies = [
        ("intensity", "0001_initial"),
        ("sites", "0002_row_security"),
        ("tenancy", "0001_scope_functions"),
    ]
    operations = [
        org_policies("intensity_org_metric"),
        org_policies("intensity_site_metric"),
        migrations.RunSQL(SAME_ORG, reverse_sql=DROP_SAME_ORG),
    ]
