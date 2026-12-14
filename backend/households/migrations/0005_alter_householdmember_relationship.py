from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('households', '0004_member_contact_and_optional_address'),
    ]

    operations = [
        migrations.AlterField(
            model_name='householdmember',
            name='relationship',
            field=models.CharField(blank=True, default='', max_length=50),
        ),
    ]
