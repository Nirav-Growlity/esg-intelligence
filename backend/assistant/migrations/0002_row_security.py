from django.db import migrations

from tenancy.rls import org_policies, person_policies

# A conversation's person must belong to its org, and a message to its conversation's person:
# row security doesn't check what a foreign key points at.
SAME_OWNER = """
ALTER TABLE assistant_conversation
    ADD CONSTRAINT assistant_conversation_user_same_org FOREIGN KEY (org_id, user_id)
        REFERENCES accounts_user (org_id, id) ON DELETE CASCADE;
ALTER TABLE assistant_message
    ADD CONSTRAINT assistant_message_same_owner FOREIGN KEY (org_id, user_id, conversation_id)
        REFERENCES assistant_conversation (org_id, user_id, id) ON DELETE CASCADE;
"""
DROP_SAME_OWNER = """
ALTER TABLE assistant_message DROP CONSTRAINT assistant_message_same_owner;
ALTER TABLE assistant_conversation DROP CONSTRAINT assistant_conversation_user_same_org;
"""


class Migration(migrations.Migration):
    dependencies = [
        ("assistant", "0001_initial"),
        ("tenancy", "0001_scope_functions"),
    ]
    operations = [
        person_policies("assistant_conversation"),
        person_policies("assistant_message"),
        org_policies("assistant_daily_use"),
        migrations.RunSQL(SAME_OWNER, reverse_sql=DROP_SAME_OWNER),
    ]
