from django.conf import settings
from django.db import migrations, models
import django.db.models.deletion


class Migration(migrations.Migration):

    dependencies = [
        ('announcements', '0003_announcement_image_announcement_image_url'),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]

    operations = [
        migrations.AlterField(
            model_name='smsnotification',
            name='initiated_by',
            field=models.ForeignKey(
                blank=True,
                help_text='The BDRRMC Chairperson who authorized this broadcast.',
                null=True,
                on_delete=django.db.models.deletion.PROTECT,
                related_name='sms_notifications_initiated',
                to=settings.AUTH_USER_MODEL,
            ),
        ),
    ]
