"""Give seeded/demo households realistic fake contact details.

Only records whose household number starts with FAKE-, DEMO- or SAMPLE- are
touched. Households encoded through the real registration flow (HH-...) and
anything a Barangay Secretary created manually are left alone.

The household's contact number is the one used for SMS; the head member's
email is the one used for Resident credentials and password resets. The linked
Resident account's contact number is kept in sync as well.
"""

from collections import defaultdict

from django.core.management.base import BaseCommand
from django.db import transaction
from django.utils import timezone

from accounts.models import User
from households.models import Household, HouseholdMember

FAKE_PREFIXES = ('FAKE-', 'DEMO-', 'SAMPLE-')
HEAD_RELATIONSHIPS = {
    'head', 'head of family', 'household head', 'head of household',
    'punong pamilya', 'punong sambahayan',
}


class Command(BaseCommand):
    help = 'Backfill fake email/contact details on seeded FAKE-/DEMO-/SAMPLE- households.'

    def add_arguments(self, parser):
        parser.add_argument(
            '--dry-run', action='store_true',
            help='Show what would change without writing to the database.',
        )

    def handle(self, *args, **options):
        households = list(
            Household.objects
            .filter(household_number__regex=r'^(FAKE-|DEMO-|SAMPLE-)')
            .select_related('resident_user')
            .order_by('household_number')
        )
        if not households:
            self.stdout.write(self.style.WARNING('No seeded households found.'))
            return

        members_by_household = defaultdict(list)
        members = (
            HouseholdMember.objects
            .filter(household_id__in=[household.household_id for household in households])
            .order_by('household_id', 'created_at')
        )
        for member in members:
            members_by_household[member.household_id].append(member)

        now = timezone.now()
        used_emails = set()
        updated_households = []
        updated_members = []
        updated_users = {}
        missing_heads = 0

        for index, household in enumerate(households, start=1):
            phone = f'0917{index:07d}'
            resident_email = (household.resident_user.email or '').strip() if household.resident_user_id else ''
            email = resident_email or f'{household.household_number.lower()}@example.invalid'
            if email in used_emails:
                email = f'{household.household_number.lower()}@example.invalid'
            used_emails.add(email)

            candidates = members_by_household.get(household.household_id, [])
            head = next(
                (
                    member for member in candidates
                    if (member.relationship or '').strip().lower() in HEAD_RELATIONSHIPS
                ),
                candidates[0] if candidates else None,
            )
            if head is None:
                missing_heads += 1
            else:
                head.email = email
                head.contact_number = phone
                head.updated_at = now
                updated_members.append(head)

            household.contact_number = phone
            household.updated_at = now
            updated_households.append(household)

            if household.resident_user_id:
                resident = household.resident_user
                resident.contact_number = phone
                updated_users[resident.user_id] = resident

        if options['dry_run']:
            sample = updated_households[:5]
            self.stdout.write(self.style.WARNING('Dry run — no changes written.'))
            for household in sample:
                self.stdout.write(
                    f'{household.household_number}: {household.contact_number}'
                )
            self.stdout.write(
                f'Would update {len(updated_households)} households, '
                f'{len(updated_members)} head members, {len(updated_users)} resident accounts.'
            )
            return

        with transaction.atomic():
            Household.objects.bulk_update(
                updated_households, ['contact_number', 'updated_at'], batch_size=500,
            )
            HouseholdMember.objects.bulk_update(
                updated_members,
                ['email', 'contact_number', 'updated_at'],
                batch_size=500,
            )
            users = list(updated_users.values())
            if users:
                User.objects.bulk_update(users, ['contact_number'], batch_size=500)

        self.stdout.write(self.style.SUCCESS(
            f'Updated {len(updated_households)} seeded households, '
            f'{len(updated_members)} head members and {len(updated_users)} resident accounts.'
        ))
        if missing_heads:
            self.stdout.write(self.style.WARNING(
                f'{missing_heads} household(s) had no member row; their email was left empty.'
            ))
