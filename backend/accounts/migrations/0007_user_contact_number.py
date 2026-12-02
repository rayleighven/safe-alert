from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('accounts', '0006_user_must_change_password'),
    ]

    operations = [
        migrations.AddField(
            model_name='user',
            name='contact_number',
            field=models.CharField(
                blank=True,
                help_text="Mobile number for this account. Evacuation centers use it when this account is chosen as the center's contact person.",
                max_length=20,
                null=True,
            ),
        ),
    ]
