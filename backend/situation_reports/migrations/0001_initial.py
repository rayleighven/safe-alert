# Initial additive migration for the barangay situation-report feature.

import uuid

import django.db.models.deletion
from django.conf import settings
from django.db import migrations, models


class Migration(migrations.Migration):
    initial = True

    dependencies = [
        ('core', '0002_disaster_barangay'),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]

    operations = [
        migrations.CreateModel(
            name='SituationReport',
            fields=[
                ('report_id', models.UUIDField(default=uuid.uuid4, editable=False, primary_key=True, serialize=False)),
                ('submitted_at', models.DateTimeField(auto_now_add=True)),
                ('affected_households', models.PositiveIntegerField(blank=True, null=True)),
                ('people_affected', models.PositiveIntegerField(blank=True, null=True)),
                ('people_evacuated', models.PositiveIntegerField(blank=True, null=True)),
                ('injured', models.PositiveIntegerField(blank=True, null=True)),
                ('missing', models.PositiveIntegerField(blank=True, null=True)),
                ('deceased', models.PositiveIntegerField(blank=True, null=True)),
                ('road_access', models.CharField(choices=[('Unknown', 'Unknown'), ('Passable', 'Passable'), ('Restricted', 'Restricted'), ('Blocked', 'Blocked')], default='Unknown', max_length=16)),
                ('water_status', models.CharField(choices=[('Unknown', 'Unknown'), ('Available', 'Available'), ('Disrupted', 'Disrupted')], default='Unknown', max_length=16)),
                ('power_status', models.CharField(choices=[('Unknown', 'Unknown'), ('Available', 'Available'), ('Disrupted', 'Disrupted')], default='Unknown', max_length=16)),
                ('communications_status', models.CharField(choices=[('Unknown', 'Unknown'), ('Available', 'Available'), ('Disrupted', 'Disrupted')], default='Unknown', max_length=16)),
                ('urgent_needs', models.TextField(blank=True)),
                ('situation_summary', models.TextField(blank=True)),
                ('barangay', models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name='situation_reports', to='core.barangay')),
                ('disaster', models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name='situation_reports', to='core.disaster')),
                ('submitted_by', models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name='situation_reports_submitted', to=settings.AUTH_USER_MODEL)),
            ],
            options={
                'db_table': 'situation_reports',
                'ordering': ['-submitted_at'],
            },
        ),
        migrations.AddIndex(
            model_name='situationreport',
            index=models.Index(fields=['disaster', 'barangay', '-submitted_at'], name='sitrep_dsb_time_idx'),
        ),
    ]

\n