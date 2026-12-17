from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ('core', '0002_disaster_barangay'),
    ]

    operations = [
        migrations.AddField(
            model_name='disaster',
            name='is_archived',
            field=models.BooleanField(default=False),
        ),
        migrations.AddField(
            model_name='disaster',
            name='archived_at',
            field=models.DateTimeField(blank=True, null=True),
        ),
    ]
