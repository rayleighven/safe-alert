from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('maps', '0002_hazardmap_map_image_alter_hazardmap_map_url'),
    ]

    operations = [
        migrations.RemoveConstraint(
            model_name='hazardmap',
            name='hazard_maps_type_valid',
        ),
        migrations.AddConstraint(
            model_name='hazardmap',
            constraint=models.CheckConstraint(
                condition=models.Q(('hazard_type__in', ['Flood', 'Storm Surge', 'Landslide', 'Earthquake', 'Other'])),
                name='hazard_maps_type_valid',
            ),
        ),
    ]
