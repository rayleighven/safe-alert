from django.conf import settings
from django.db import migrations, models
import django.db.models.deletion


class Migration(migrations.Migration):

    dependencies = [
        ('announcements', '0004_smsnotification_initiated_by_nullable'),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]

    operations = [
        migrations.AlterField(
            model_name='smsnotification',
            name='initiated_by',
            field=models.ForeignKey(
                blank=True,
                help_text='The barangay official who sent this broadcast. Sending is a '
                          'single step — every barangay official account may send, with no '
                          'separate authorization.',
                null=True,
                on_delete=django.db.models.deletion.PROTECT,
                related_name='sms_notifications_initiated',
                to=settings.AUTH_USER_MODEL,
            ),
        ),
    ]
