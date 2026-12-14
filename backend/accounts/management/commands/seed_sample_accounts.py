import secrets

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from accounts.models import User
from core.choices import UserRole, UserStatus
from core.models import Barangay
from households.models import Household, HouseholdMember

# (username, role, barangay_name_or_None, extra_fields)
SAMPLE_ACCOUNTS = [
    ('sample_secretary', UserRole.BARANGAY_SECRETARY, 'Poblacion', {}),
    ('sample_mdrrmo', UserRole.MDRRMO_OFFICER, None, {}),
    ('sample_bdrrmc', UserRole.BDRRMC_CHAIRPERSON, 'Cambanac', {}),
    ('sample_tanod', UserRole.BARANGAY_KAGAWAD_TANOD, 'Cambanac', {}),
    ('sample_healthworker', UserRole.BARANGAY_HEALTHWORKER, 'Cambanac', {'assigned_purok': 'Purok 1'}),
]

SAMPLE_BARANGAYS = {
    'Cambanac': {'municipality': 'Baclayon', 'province': 'Bohol', 'contact_number': '0000000001'},
    'Poblacion': {'municipality': 'Baclayon', 'province': 'Bohol', 'contact_number': '0000000002'},
}


class Command(BaseCommand):
    help = 'Creates one sample/test account per user role for local development and testing.'

    def handle(self, *args, **options):
        if not settings.DEBUG:
            raise CommandError(
                'Refusing to run: DJANGO_DEBUG is not enabled. This command creates '
                'development-only sample accounts and must not run in production.'
            )

        with transaction.atomic():
            barangays = self._create_barangays()
            summary = self._create_role_accounts(barangays)
            summary.append(self._create_resident_account(barangays))

        self._print_summary(summary)

    def _create_barangays(self):
        barangays = {}
        for name, fields in SAMPLE_BARANGAYS.items():
            barangay, created = Barangay.objects.get_or_create(name=name, defaults=fields)
            barangays[name] = barangay
            self.stdout.write(f"{'Created' if created else 'Found'} barangay: {name}")
        return barangays

    def _create_role_accounts(self, barangays):
        summary = []
        for username, role, barangay_name, extra_fields in SAMPLE_ACCOUNTS:
            barangay = barangays[barangay_name] if barangay_name else None
            user, created = User.objects.get_or_create(
                username=username,
                defaults={
                    'role': role,
                    'barangay': barangay,
                    'status': UserStatus.ACTIVE,
                    **extra_fields,
                },
            )
            if created:
                password = secrets.token_urlsafe(24)
                user.set_password(password)
                user.save(update_fields=['password'])
                password_note = password
            else:
                password_note = 'already exists - password unchanged'
            summary.append((username, role, barangay_name or '-', password_note))
        return summary

    def _create_resident_account(self, barangays):
        secretary = User.objects.get(username='sample_secretary')
        contact_number = '09179000001'
        resident_email = 'sample_resident@example.invalid'
        household, created = Household.objects.get_or_create(
            household_number='SAMPLE-0001',
            defaults={
                'barangay': barangays['Cambanac'],
                'head_of_family': 'Sample Head of Family',
                'contact_number': contact_number,
                'address': 'Sample Address, Cambanac, Baclayon, Bohol',
                'purok': 'Purok 1',
                'total_members': 4,
                'encoded_by': secretary,
            },
        )

        if household.resident_user_id:
            resident = household.resident_user
            resident.email = resident.email or resident_email
            resident.contact_number = contact_number
            resident.save(update_fields=['email', 'contact_number'])
            password_note = 'already exists - password unchanged'
        else:
            resident = User(
                username='sample_resident',
                email=resident_email,
                contact_number=contact_number,
                role=UserRole.RESIDENT,
                barangay=household.barangay,
                status=UserStatus.ACTIVE,
            )
            password = secrets.token_urlsafe(24)
            resident.set_password(password)
            resident.save()
            household.resident_user = resident
            password_note = password

        household.contact_number = contact_number
        household.save(update_fields=['contact_number', 'resident_user'])

        HouseholdMember.objects.update_or_create(
            household=household,
            relationship='Head',
            defaults={
                'full_name': 'Sample Head of Family',
                'age': 40,
                'sex': 'Male',
                'email': resident_email,
                'contact_number': contact_number,
            },
        )
        return ('sample_resident', UserRole.RESIDENT, 'Cambanac', password_note)

    def _print_summary(self, summary):
        self.stdout.write('')
        self.stdout.write(self.style.SUCCESS('Sample accounts:'))
        self.stdout.write(f"{'username':<22}{'role':<26}{'barangay':<12}generated password or status")
        for username, role, barangay_name, password_note in summary:
            self.stdout.write(f'{username:<22}{role:<26}{barangay_name:<12}{password_note}')
