from django.core.management.base import BaseCommand

from announcements.dispatch import dispatch_pending_logs, reconcile_pending_logs


class Command(BaseCommand):
    help = 'Send queued SMSLog rows and reconcile pending live Semaphore statuses.'

    def add_arguments(self, parser):
        parser.add_argument(
            '--limit', type=int, default=500,
            help='Maximum number of queued messages to process in this run.',
        )
        parser.add_argument(
            '--skip-reconcile', action='store_true',
            help='Skip polling Semaphore for previously queued/pending messages.',
        )

    def handle(self, *args, **options):
        limit = max(options['limit'], 1)
        sent = dispatch_pending_logs(limit=limit)
        reconciled = 0 if options['skip_reconcile'] else reconcile_pending_logs(limit=limit)
        self.stdout.write(
            self.style.SUCCESS(
                f'Processed {sent} queued SMS message(s) and updated {reconciled} pending status(es).'
            )
        )
