"""Django management command to sync Shopify orders to everstox via Celery."""
import sys

from django.core.management.base import BaseCommand

from shopify_connector.tasks import sync_orders_task


class Command(BaseCommand):
    """Sync Shopify orders to everstox via Celery task queue."""

    help = "Trigger Celery task to sync Shopify orders to everstox"

    def add_arguments(self, parser):
        """Add command arguments."""
        parser.add_argument(
            "--async",
            action="store_true",
            dest="async_mode",
            help="Run task asynchronously (don't wait for result)",
        )
        parser.add_argument(
            "--timeout",
            type=int,
            default=300,
            help="Timeout in seconds when waiting for task result (default: 300)",
        )

    def handle(self, *args, **options):
        """Execute the command."""
        async_mode = options["async_mode"]
        timeout = options["timeout"]

        self.stdout.write(
            self.style.SUCCESS("🚀 Triggering Celery task: sync_orders_task")
        )

        # Trigger the Celery task
        result = sync_orders_task.apply_async()

        self.stdout.write(
            self.style.SUCCESS(f"✓ Task queued with ID: {result.id}")
        )

        if async_mode:
            self.stdout.write(
                self.style.WARNING(
                    f"\n📋 Task running in background. Monitor via:\n"
                    f"   - Flower dashboard: http://localhost:5555\n"
                    f"   - Logs: docker-compose logs -f celery-worker"
                )
            )
            return

        # Wait for result
        self.stdout.write(
            self.style.WARNING(f"⏳ Waiting for task to complete (timeout: {timeout}s)...")
        )

        try:
            task_result = result.get(timeout=timeout)

            # Print summary
            self.stdout.write(
                self.style.SUCCESS(
                    f"\n✓ Sync completed successfully!"
                    f"\n  Total fetched: {task_result.get('total', 0)}"
                    f"\n  Successfully prepared: {task_result.get('successful', 0)}"
                    f"\n  Failed: {task_result.get('failed', 0)}"
                    f"\n  Filtered by tags: {task_result.get('filtered', 0)}"
                    f"\n  Already processed: {task_result.get('already_processed', 0)}"
                )
            )

        except Exception as e:
            self.stdout.write(
                self.style.ERROR(
                    f"\n✗ Task failed or timed out: {e}\n"
                    f"  Check logs: docker-compose logs -f celery-worker"
                )
            )
            sys.exit(1)
