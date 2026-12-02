from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('households', '0003_householdmember_email_other_flag'),
    ]

    operations = [
        migrations.AddField(
            model_name='householdmember',
            name='contact_number',
            field=models.CharField(
                blank=True,
                help_text="This member's mobile number. The head of the family's number is "
                          'also used as the household contact for SMS broadcasts.',
                max_length=20,
                null=True,
            ),
        ),
        migrations.AlterField(
            model_name='household',
            name='contact_number',
            field=models.CharField(blank=True, default='', max_length=20),
        ),
        migrations.AlterField(
            model_name='household',
            name='address',
            field=models.TextField(blank=True, default=''),
        ),
    ]
