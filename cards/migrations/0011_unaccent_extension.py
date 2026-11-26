from django.contrib.postgres.operations import UnaccentExtension
from django.db import migrations


class Migration(migrations.Migration):

    dependencies = [
        ('cards', '0010_alter_boxtype_unique_together_remove_boxtype_set_and_more'),
    ]

    operations = [
        UnaccentExtension(),
    ]
