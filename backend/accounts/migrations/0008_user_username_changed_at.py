from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('accounts', '0007_user_contact_number'),
    ]

    operations = [
        migrations.AddField(
            model_name='user',
            name='username_changed_at',
            field=models.DateTimeField(
                blank=True,
                help_text='When the owner last changed their username (allowed once every 30 days).',
                null=True,
            ),
        ),
    ]
