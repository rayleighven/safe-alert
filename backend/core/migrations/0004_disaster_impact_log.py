import uuid

import django.db.models.deletion
from django.conf import settings
from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ('core', '0003_disaster_archive'),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]

    operations = [
        migrations.RemoveField(
            model_name='disaster',
            name='archived_at',
        ),
        migrations.RemoveField(
            model_name='disaster',
            name='is_archived',
        ),
        migrations.CreateModel(
            name='DisasterImpact',
            fields=[
                ('impact_id', models.UUIDField(default=uuid.uuid4, editable=False, primary_key=True, serialize=False)),
                ('logged_at', models.DateTimeField(auto_now=True)),
                ('affected_households', models.PositiveIntegerField(blank=True, null=True)),
                ('people_affected', models.PositiveIntegerField(blank=True, null=True)),
                ('people_evacuated', models.PositiveIntegerField(blank=True, null=True)),
                ('injured', models.PositiveIntegerField(blank=True, null=True)),
                ('missing', models.PositiveIntegerField(blank=True, null=True)),
                ('deceased', models.PositiveIntegerField(blank=True, null=True)),
                ('houses_damaged', models.PositiveIntegerField(blank=True, null=True)),
                ('houses_destroyed', models.PositiveIntegerField(blank=True, null=True)),
                ('estimated_damage_cost', models.DecimalField(blank=True, decimal_places=2, max_digits=14, null=True)),
                ('infrastructure_damage', models.TextField(blank=True)),
                ('agriculture_damage', models.TextField(blank=True)),
                ('other_damage', models.TextField(blank=True)),
                ('disaster', models.OneToOneField(on_delete=django.db.models.deletion.PROTECT, related_name='impact_record', to='core.disaster')),
                ('logged_by', models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name='disaster_impacts_logged', to=settings.AUTH_USER_MODEL)),
            ],
            options={
                'db_table': 'disaster_impacts',
                'ordering': ['-logged_at'],
            },
        ),
    ]
