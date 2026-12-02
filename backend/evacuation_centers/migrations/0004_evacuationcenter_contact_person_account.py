from django.conf import settings
from django.db import migrations, models
import django.db.models.deletion


class Migration(migrations.Migration):

    dependencies = [
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
        ('evacuation_centers', '0003_evacuationcenter_latitude_longitude'),
    ]

    operations = [
        migrations.AddField(
            model_name='evacuationcenter',
            name='contact_person_account',
            field=models.ForeignKey(
                blank=True,
                help_text="Barangay account whose name and contact number identify this center's contact person.",
                null=True,
                on_delete=django.db.models.deletion.SET_NULL,
                related_name='evacuation_centers_as_contact',
                to=settings.AUTH_USER_MODEL,
            ),
        ),
    ]
