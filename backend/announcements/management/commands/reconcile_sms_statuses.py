from django.core.management.base import BaseCommand

from announcements.dispatch import reconcile_pending_logs


class Command(BaseCommand):
    help = 'Poll Semaphore for Pending/Queued SMSLog rows and reconcile broadcast statuses.'

    def add_arguments(self, parser):
        parser.add_argument(
            '--limit', type=int, default=500,
            help='Maximum number of pending SMS logs to check in this run.',
        )

    def handle(self, *args, **options):
        updated = reconcile_pending_logs(limit=max(options['limit'], 1))
        self.stdout.write(self.style.SUCCESS(f'Updated {updated} pending SMS log(s).'))
