
from django.db import migrations


def create_additional_roles(apps, schema_editor):
    Group = apps.get_model("auth", "Group")
    db_alias = schema_editor.connection.alias

    roles = [
        "Student",
        "Department Head",
    ]

    for role in roles:
        Group.objects.using(db_alias).get_or_create(name=role)


class Migration(migrations.Migration):

    dependencies = [
        ("students", "0007_learningoutcomeprogramoutcome_po_lo_lookup_idx"),
        ("auth", "0012_alter_user_first_name_max_length"),
    ]

    operations = [
        migrations.RunPython(
            create_additional_roles,
            migrations.RunPython.noop,
        ),
    ]
