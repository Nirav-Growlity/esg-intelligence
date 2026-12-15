from django.db import migrations

from tenancy.rls import org_policies

# An entry's site and its Q4 parent must belong to the entry's org. Row security on org_id alone
# would let an org-A row point at an org-B site or entry, so the database refuses it.
SAME_ORG = """
ALTER TABLE ghg_entry
    ADD CONSTRAINT entry_site_same_org FOREIGN KEY (org_id, site_id)
        REFERENCES sites_site (org_id, id),
    ADD CONSTRAINT entry_parent_same_org FOREIGN KEY (org_id, parent_id)
        REFERENCES ghg_entry (org_id, id);
"""
DROP_SAME_ORG = """
ALTER TABLE ghg_entry
    DROP CONSTRAINT entry_site_same_org,
    DROP CONSTRAINT entry_parent_same_org;
"""


class Migration(migrations.Migration):
    dependencies = [
        ("ghg", "0001_initial"),
        ("sites", "0002_row_security"),
        ("tenancy", "0001_scope_functions"),
    ]
    operations = [
        org_policies("ghg_entry"),
        migrations.RunSQL(SAME_ORG, reverse_sql=DROP_SAME_ORG),
    ]
