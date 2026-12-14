from django.db import migrations

ROLES = ["super_admin", "admin", "admin_user"]


def add_roles(apps, schema_editor):
    setting = apps.get_model("accounts", "PlatformRoleSetting")
    for key in ROLES:
        setting.objects.get_or_create(key=key)


def remove_roles(apps, schema_editor):
    apps.get_model("accounts", "PlatformRoleSetting").objects.filter(key__in=ROLES).delete()


class Migration(migrations.Migration):
    dependencies = [("accounts", "0002_row_security")]
    operations = [migrations.RunPython(add_roles, remove_roles)]
