"""Main application logic for Shopify to everstox connector."""
import asyncio
import logging
from datetime import datetime
from typing import Optional

from rich.console import Console
from rich.logging import RichHandler
from rich.progress import Progress, SpinnerColumn, TextColumn
from rich.table import Table

from shopify_connector.config import settings
from shopify_connector.services.everstox_client import EverstoxClient
from shopify_connector.services.shopify_client import ShopifyClient
from shopify_connector.services.transformer import OrderTransformer
from shopify_connector.utils.db_idempotency import DatabaseIdempotencyTracker
from shopify_connector.utils.tag_handler import TagHandler

# Configure logging
logging.basicConfig(
    level=settings.log_level,
    format="%(message)s",
    handlers=[RichHandler(rich_tracebacks=True)],
)
logger = logging.getLogger(__name__)
console = Console()


class OrderSyncStats:
    """Track statistics for order synchronization."""

    def __init__(self):
        """Initialize stats."""
        self.total_fetched = 0
        self.already_processed = 0
        self.filtered_by_tags = 0
        self.transformation_failed = 0
        self.successfully_prepared = 0
        self.errors = 0
        self.filtered_orders = []

    def print_summary(self):
        """Print a summary table of the sync operation."""
        table = Table(title="Order Sync Summary")
        table.add_column("Metric", style="cyan")
        table.add_column("Count", style="magenta", justify="right")

        table.add_row("Total Orders Fetched", str(self.total_fetched))
        table.add_row("Already Processed (Skipped)", str(self.already_processed))
        table.add_row("Filtered by Tags", str(self.filtered_by_tags))
        table.add_row("Transformation Failed", str(self.transformation_failed))
        table.add_row("Successfully Prepared", str(self.successfully_prepared))
        table.add_row("Errors", str(self.errors))

        console.print(table)

        if self.filtered_orders:
            console.print("\n[yellow]Filtered Orders:[/yellow]")
            for order_num, reason in self.filtered_orders:
                console.print(f"  - {order_num}: {reason}")


async def sync_orders():
    """
    Main function to sync orders from Shopify to everstox.

    Returns:
        OrderSyncStats: Statistics about the sync operation
    """
    stats = OrderSyncStats()

    # Initialize components
    shopify_client = ShopifyClient()
    transformer = OrderTransformer()
    everstox_client = EverstoxClient()
    idempotency_tracker = DatabaseIdempotencyTracker()
    tag_handler = TagHandler()

    logger.info(f"Starting order sync (Dry Run: {settings.dry_run})")
    logger.info(f"Fetching orders from last {settings.days_lookback} days")

    try:
        with Progress(
            SpinnerColumn(),
            TextColumn("[progress.description]{task.description}"),
            console=console,
        ) as progress:
            task = progress.add_task("Fetching and processing orders...", total=None)

            async for shopify_order in shopify_client.fetch_orders():
                stats.total_fetched += 1
                order_number = shopify_order.get("name", "UNKNOWN")
                order_id = shopify_order.get("legacyResourceId", shopify_order.get("id", ""))

                # Parse shopify created_at timestamp
                shopify_created_at = None
                if created_at_str := shopify_order.get("createdAt"):
                    try:
                        shopify_created_at = datetime.fromisoformat(created_at_str.replace('Z', '+00:00'))
                    except (ValueError, AttributeError):
                        pass

                progress.update(
                    task, description=f"Processing order {order_number} ({stats.total_fetched})"
                )

                # Check idempotency
                if idempotency_tracker.is_processed(str(order_id)):
                    logger.debug(f"Order {order_number} already processed, skipping")
                    stats.already_processed += 1
                    continue

                # Check tag filters
                tags = shopify_order.get("tags", [])
                should_process, reason = tag_handler.should_process_order(tags)

                if not should_process:
                    logger.info(f"Filtering out order {order_number}: {reason}")
                    stats.filtered_by_tags += 1
                    stats.filtered_orders.append((order_number, reason))
                    idempotency_tracker.mark_filtered(
                        order_id=str(order_id),
                        order_number=order_number,
                        reason=reason,
                        shopify_created_at=shopify_created_at
                    )
                    continue

                # Transform to everstox format
                everstox_order = transformer.transform(shopify_order)

                if not everstox_order:
                    logger.warning(f"Failed to transform order {order_number}")
                    stats.transformation_failed += 1
                    idempotency_tracker.mark_failed(
                        order_id=str(order_id),
                        order_number=order_number,
                        error_message="Transformation failed - no items to process",
                        shopify_created_at=shopify_created_at
                    )
                    continue

                # Send to everstox (dry-run mode will just log)
                result = await everstox_client.send_order(everstox_order)

                if result.get("status") in ["dry_run", "sent"]:
                    stats.successfully_prepared += 1
                    # Mark as processed
                    idempotency_tracker.mark_processed(
                        order_id=str(order_id),
                        order_number=order_number,
                        status="SUCCESS",
                        shopify_created_at=shopify_created_at
                    )
                else:
                    stats.errors += 1
                    error_msg = result.get('error', 'Unknown error')
                    logger.error(f"Failed to send order {order_number}: {error_msg}")
                    idempotency_tracker.mark_failed(
                        order_id=str(order_id),
                        order_number=order_number,
                        error_message=error_msg,
                        shopify_created_at=shopify_created_at
                    )

        logger.info("Order sync completed")

    except Exception as e:
        logger.error(f"Error during order sync: {e}", exc_info=True)
        stats.errors += 1

    return stats


def main():
    """CLI entry point."""
    console.print("\n[bold blue]Shopify to everstox Order Connector[/bold blue]\n")
    console.print(f"Shop: {settings.shopify_shop_url}")
    console.print(f"everstox API: {settings.everstox_api_url}")
    console.print(f"Dry Run: [yellow]{settings.dry_run}[/yellow]\n")

    # Run the async sync
    stats = asyncio.run(sync_orders())

    # Print summary
    console.print("\n")
    stats.print_summary()

    console.print(f"\n[green]Sync complete![/green]")


if __name__ == "__main__":
    main()
