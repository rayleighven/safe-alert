from django.core.management.base import BaseCommand

from announcements.dispatch import dispatch_pending_logs


class Command(BaseCommand):
    help = 'Send queued SMSLog rows created while SMS_ASYNC is enabled.'

    def add_arguments(self, parser):
        parser.add_argument(
            '--limit', type=int, default=500,
            help='Maximum number of queued messages to process in this run.',
        )

    def handle(self, *args, **options):
        sent = dispatch_pending_logs(limit=max(options['limit'], 1))
        self.stdout.write(self.style.SUCCESS(f'Processed {sent} queued SMS message(s).'))
