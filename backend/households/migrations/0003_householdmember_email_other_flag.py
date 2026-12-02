from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('households', '0002_householdmember_birth_date_householdmember_occupation'),
    ]

    operations = [
        migrations.AddField(
            model_name='householdmember',
            name='email',
            field=models.EmailField(
                blank=True,
                help_text='Required for the head of the family so the household can receive '
                          'credentials and advisories; optional for other members.',
                max_length=254,
                null=True,
            ),
        ),
        migrations.AddField(
            model_name='householdmember',
            name='other_flag',
            field=models.CharField(
                blank=True,
                help_text='Any other sectoral flag the Barangay Healthworker recorded '
                          '(OFW, solo parent, out-of-school youth, ...).',
                max_length=100,
                null=True,
            ),
        ),
    ]
