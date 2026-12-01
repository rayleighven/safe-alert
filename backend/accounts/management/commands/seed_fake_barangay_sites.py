from io import BytesIO

from django.conf import settings
from django.core.files.base import ContentFile
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from PIL import Image, ImageDraw, ImageFont

from accounts.models import User
from core.choices import CenterStatus, HazardType
from core.models import Barangay
from evacuation_centers.models import EvacuationCenter
from maps.models import HazardMap


SITES = {
    'Poblacion': [
        ('Demo Poblacion Community Hall', 'Purok 1', 160),
        ('Demo Poblacion Elementary School', 'Purok 3', 240),
    ],
    'Cambanac': [
        ('Demo Cambanac Barangay Hall', 'Purok 1', 120),
        ('Demo Cambanac Covered Court', 'Purok 4', 200),
    ],
}
HAZARDS = (
    (HazardType.FLOOD, 'Flood exposure'),
    (HazardType.STORM_SURGE, 'Storm surge exposure'),
    (HazardType.LANDSLIDE, 'Landslide exposure'),
)
HAZARD_COLORS = {
    HazardType.FLOOD: (38, 132, 191, 120),
    HazardType.STORM_SURGE: (41, 143, 153, 120),
    HazardType.LANDSLIDE: (200, 111, 44, 130),
}


class Command(BaseCommand):
    help = 'Create synthetic evacuation centers and hazard exposure map references for both barangays.'

    def handle(self, *args, **options):
        if not settings.DEBUG:
            raise CommandError('Refusing to create synthetic barangay sites unless DJANGO_DEBUG is enabled.')

        with transaction.atomic():
            center_count = 0
            map_count = 0
            for barangay_name, site_rows in SITES.items():
                barangay = Barangay.objects.filter(name__iexact=barangay_name).first()
                if not barangay:
                    raise CommandError(f'Create the {barangay_name} barangay before running this command.')
                manager = User.objects.filter(
                    username=f"fake_{'pob' if barangay_name == 'Poblacion' else 'cam'}_chairperson",
                    barangay=barangay,
                ).first()
                if not manager:
                    raise CommandError(f'Create a synthetic Chairperson account for {barangay_name} first.')

                for name, purok, capacity in site_rows:
                    EvacuationCenter.objects.update_or_create(
                        barangay=barangay,
                        name=name,
                        defaults={
                            'address': f'{purok}, {barangay_name}, Baclayon, Bohol',
                            'capacity': capacity,
                            'current_occupancy': 0,
                            'status': CenterStatus.ACTIVE,
                            'contact_person': 'Demo Site Coordinator',
                            'contact_number': '0000000000',
                            'managed_by': manager,
                            'is_archived': False,
                            'archived_at': None,
                        },
                    )
                    center_count += 1

                for hazard_type, label in HAZARDS:
                    title = f'Synthetic {label} - {barangay_name}'
                    hazard_map, _ = HazardMap.objects.update_or_create(
                        barangay=barangay,
                        map_title=title,
                        defaults={
                            'hazard_type': hazard_type,
                            'source': 'Synthetic Demo Data',
                            'map_url': '',
                            'description': (
                                'Fictional exposure-map record for interface testing. '
                                'It does not contain a real geographic layer or official hazard assessment.'
                            ),
                            'uploaded_by': manager,
                            'is_archived': False,
                            'archived_at': None,
                        },
                    )
                    if not hazard_map.map_image:
                        file_name = (
                            f"synthetic_demo/{'pob' if barangay_name == 'Poblacion' else 'cam'}_"
                            f'{hazard_type.lower().replace(" ", "_")}.png'
                        )
                        hazard_map.map_image.save(
                            file_name,
                            ContentFile(self._render_exposure_map(barangay_name, hazard_type)),
                            save=True,
                        )
                    map_count += 1

        self.stdout.write(self.style.SUCCESS(
            f'Created or refreshed {center_count} synthetic evacuation centers and '
            f'{map_count} synthetic hazard map records.'
        ))

    def _render_exposure_map(self, barangay_name, hazard_type):
        image = Image.new('RGB', (1200, 760), '#f5f7f1')
        draw = ImageDraw.Draw(image)

        def font(size):
            for font_name in ('arial.ttf', 'DejaVuSans.ttf'):
                try:
                    return ImageFont.truetype(font_name, size)
                except OSError:
                    pass
            return ImageFont.load_default()

        draw.rectangle((0, 0, 1200, 106), fill='#123c43')
        draw.text((44, 22), f'{hazard_type.upper()} EXPOSURE', fill='white', font=font(34))
        draw.text((46, 68), f'{barangay_name.upper()}  /  BACLAYON, BOHOL  /  SYNTHETIC SAMPLE', fill='#d2e5dd', font=font(16))

        map_box = (44, 138, 850, 670)
        draw.rounded_rectangle(map_box, radius=18, fill='#e8efe1', outline='#cbd5c0', width=2)
        shade = Image.new('RGBA', image.size, (0, 0, 0, 0))
        shade_draw = ImageDraw.Draw(shade)
        zone = HAZARD_COLORS[hazard_type]
        if hazard_type == HazardType.FLOOD:
            polygons = [
                [(44, 520), (185, 472), (302, 500), (390, 464), (500, 505), (612, 470), (736, 510), (850, 480), (850, 670), (44, 670)],
                [(420, 250), (508, 220), (585, 260), (570, 348), (476, 364), (396, 318)],
            ]
        elif hazard_type == HazardType.STORM_SURGE:
            polygons = [
                [(44, 400), (142, 374), (255, 398), (335, 444), (300, 500), (220, 485), (145, 520), (44, 494)],
                [(44, 540), (190, 518), (282, 546), (350, 610), (324, 670), (44, 670)],
            ]
        else:
            polygons = [
                [(560, 138), (850, 138), (850, 360), (790, 388), (720, 340), (658, 365), (590, 300)],
                [(690, 420), (850, 394), (850, 670), (758, 670), (704, 594), (734, 518)],
            ]
        for polygon in polygons:
            shade_draw.polygon(polygon, fill=zone)
        image = Image.alpha_composite(image.convert('RGBA'), shade).convert('RGB')
        draw = ImageDraw.Draw(image)

        # Streets and blocks form a schematic only; they are not geographic data.
        for y in (235, 335, 435, 535, 625):
            draw.line((65, y, 825, y - 18), fill='#fffdf8', width=13)
            draw.line((65, y, 825, y - 18), fill='#d7d9ce', width=1)
        for x in (160, 285, 410, 535, 660, 785):
            draw.line((x, 156, x + 14, 650), fill='#fffdf8', width=11)
            draw.line((x, 156, x + 14, 650), fill='#d7d9ce', width=1)

        for x, y, label in ((102, 182, 'Purok 1'), (485, 400, 'Purok 3'), (690, 570, 'Purok 5')):
            draw.rounded_rectangle((x, y, x + 104, y + 32), radius=7, fill='#ffffff', outline='#d2d9ce')
            draw.text((x + 9, y + 8), label, fill='#34443d', font=font(13))

        legend_box = (884, 138, 1156, 670)
        draw.rounded_rectangle(legend_box, radius=18, fill='white', outline='#d8dfd4', width=2)
        draw.text((914, 168), 'Map key', fill='#172f2c', font=font(25))
        draw.text((914, 220), hazard_type, fill='#34443d', font=font(19))
        draw.rounded_rectangle((914, 266, 1126, 316), radius=8, fill=zone[:3], outline='#6b7470')
        draw.text((914, 336), 'Illustrative exposure zone', fill='#52615a', font=font(15))
        draw.line((914, 390, 1126, 390), fill='#d8dfd4', width=2)
        draw.text((914, 420), 'Schematic only', fill='#172f2c', font=font(18))
        draw.text((914, 455), 'No real boundary,', fill='#52615a', font=font(15))
        draw.text((914, 478), 'coordinates, or risk', fill='#52615a', font=font(15))
        draw.text((914, 501), 'assessment included.', fill='#52615a', font=font(15))
        draw.rounded_rectangle((904, 564, 1138, 624), radius=10, fill='#fff3e2', outline='#efc58e')
        draw.text((921, 582), 'DEMO  /  NOT OFFICIAL', fill='#7b3e16', font=font(14))

        draw.text((48, 704), 'FICTIONAL SAMPLE MAP  ·  NOT FOR NAVIGATION OR EMERGENCY DECISIONS', fill='#6b4b2b', font=font(17))
        output = BytesIO()
        image.save(output, format='PNG', optimize=True)
        return output.getvalue()
