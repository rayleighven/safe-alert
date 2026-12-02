from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('evacuation_centers', '0002_evacuationcenter_photo_evacuationcenter_photo_url'),
    ]

    operations = [
        migrations.AddField(
            model_name='evacuationcenter',
            name='latitude',
            field=models.DecimalField(
                blank=True,
                decimal_places=6,
                help_text='Latitude of the center, set by clicking the map when the center is encoded.',
                max_digits=9,
                null=True,
            ),
        ),
        migrations.AddField(
            model_name='evacuationcenter',
            name='longitude',
            field=models.DecimalField(
                blank=True,
                decimal_places=6,
                help_text='Longitude of the center, set by clicking the map when the center is encoded.',
                max_digits=9,
                null=True,
            ),
        ),
    ]
