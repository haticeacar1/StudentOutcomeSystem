from django.db import migrations


def create_user_roles(apps, schema_editor):
    Group = apps.get_model("auth", "Group")
    db_alias = schema_editor.connection.alias

    roles = ["Admin", "Instructor", "Viewer"]

    for role in roles:
        Group.objects.using(db_alias).get_or_create(
            name=role
        )


class Migration(migrations.Migration):

    dependencies = [
        ("students", "0005_course_po_materialized_view"),
        ("auth", "0012_alter_user_first_name_max_length"),
    ]

    operations = [
        migrations.RunPython(
            create_user_roles,
            migrations.RunPython.noop
        ),
    ]