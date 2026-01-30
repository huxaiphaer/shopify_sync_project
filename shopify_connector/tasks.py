"""Celery tasks for order processing."""
import asyncio
import logging

from celery import Task

from shopify_connector.celery_app import app
from shopify_connector.services.everstox_client import EverstoxClient
from shopify_connector.services.shopify_client import ShopifyClient
from shopify_connector.services.transformer import OrderTransformer
from shopify_connector.utils.db_idempotency import DatabaseIdempotencyTracker
from shopify_connector.utils.tag_handler import TagHandler

logger = logging.getLogger(__name__)


class OrderSyncTask(Task):
    """Custom task class for order synchronization."""

    def on_failure(self, exc, task_id, args, kwargs, einfo):
        """Handle task failure."""
        logger.error(f"Task {task_id} failed: {exc}")

    def on_success(self, retval, task_id, args, kwargs):
        """Handle task success."""
        logger.info(f"Task {task_id} completed successfully")


@app.task(base=OrderSyncTask, bind=True, name="shopify_connector.tasks.sync_orders_task")
def sync_orders_task(self):
    """
    Celery task to sync orders from Shopify to everstox.

    This task can be called:
    - Manually: sync_orders_task.delay()
    - Scheduled: Via Celery Beat (configured in celery_app.py)
    - Via API/webhook: Trigger from external system
    """
    logger.info(f"Starting order sync task (task_id: {self.request.id})")

    try:
        # Run the async sync function
        result = asyncio.run(_sync_orders_async())

        logger.info(
            f"Order sync completed: {result['successful']} successful, "
            f"{result['failed']} failed, {result['filtered']} filtered"
        )

        return result

    except Exception as e:
        logger.error(f"Order sync task failed: {e}", exc_info=True)
        raise


@app.task(name="shopify_connector.tasks.process_single_order")
def process_single_order_task(order_id: str):
    """
    Process a single order by ID.

    Args:
        order_id: Shopify order ID to process

    Returns:
        dict: Result of processing
    """
    logger.info(f"Processing single order: {order_id}")

    try:
        result = asyncio.run(_process_single_order_async(order_id))
        return result
    except Exception as e:
        logger.error(f"Failed to process order {order_id}: {e}", exc_info=True)
        raise


async def _sync_orders_async():
    """Async function to sync all orders."""
    stats = {"successful": 0, "failed": 0, "filtered": 0, "already_processed": 0}

    # Initialize components
    shopify_client = ShopifyClient()
    transformer = OrderTransformer()
    everstox_client = EverstoxClient()
    idempotency_tracker = DatabaseIdempotencyTracker()
    tag_handler = TagHandler()

    try:
        async for shopify_order in shopify_client.fetch_orders():
            order_number = shopify_order.get("name", "UNKNOWN")
            order_id = shopify_order.get("legacyResourceId", shopify_order.get("id", ""))

            # Parse shopify created_at timestamp
            from datetime import datetime
            shopify_created_at = None
            if created_at_str := shopify_order.get("createdAt"):
                try:
                    shopify_created_at = datetime.fromisoformat(created_at_str.replace('Z', '+00:00'))
                except (ValueError, AttributeError):
                    pass

            # Check idempotency
            if idempotency_tracker.is_processed(str(order_id)):
                stats["already_processed"] += 1
                continue

            # Check tag filters
            tags = shopify_order.get("tags", [])
            should_process, reason = tag_handler.should_process_order(tags)

            if not should_process:
                logger.info(f"Filtering out order {order_number}: {reason}")
                stats["filtered"] += 1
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
                error_msg = f"Failed to transform order {order_number}"
                logger.warning(error_msg)
                stats["failed"] += 1
                idempotency_tracker.mark_failed(
                    order_id=str(order_id),
                    order_number=order_number,
                    error_message="Transformation failed - no items to process",
                    shopify_created_at=shopify_created_at
                )
                continue

            # Send to everstox
            result = await everstox_client.send_order(everstox_order)

            if result.get("status") in ["dry_run", "sent"]:
                stats["successful"] += 1
                idempotency_tracker.mark_processed(
                    order_id=str(order_id),
                    order_number=order_number,
                    status="SUCCESS",
                    shopify_created_at=shopify_created_at
                )
            else:
                stats["failed"] += 1
                error_msg = result.get('error', 'Unknown error')
                logger.error(f"Failed to send order {order_number}: {error_msg}")
                idempotency_tracker.mark_failed(
                    order_id=str(order_id),
                    order_number=order_number,
                    error_message=error_msg,
                    shopify_created_at=shopify_created_at
                )

    except Exception as e:
        logger.error(f"Error during order sync: {e}", exc_info=True)
        stats["failed"] += 1

    return stats


async def _process_single_order_async(order_id: str):
    """Async function to process a single order."""
    # This would need additional implementation to fetch a single order by ID
    # For now, it's a placeholder
    logger.info(f"Processing order {order_id}")
    return {"status": "processed", "order_id": order_id}


@app.task(name="shopify_connector.tasks.clear_old_processed_orders")
def clear_old_processed_orders_task(days: int = 30):
    """
    Clear processed orders older than specified days.

    Args:
        days: Number of days to keep

    Returns:
        dict: Number of orders cleared
    """
    from datetime import datetime, timedelta
    from django.utils import timezone
    from shopify_connector.models.django_models import ProcessedOrder

    logger.info(f"Clearing processed orders older than {days} days")

    try:
        cutoff_date = timezone.now() - timedelta(days=days)
        deleted_count, _ = ProcessedOrder.objects.filter(
            processed_at__lt=cutoff_date
        ).delete()

        logger.info(f"Cleared {deleted_count} processed orders older than {days} days")
        return {"status": "completed", "cleared": deleted_count}
    except Exception as e:
        logger.error(f"Error clearing old processed orders: {e}", exc_info=True)
        return {"status": "error", "error": str(e), "cleared": 0}
