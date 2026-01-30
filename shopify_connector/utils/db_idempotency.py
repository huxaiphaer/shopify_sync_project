"""Database-based idempotency tracking using Django ORM."""
import logging
from datetime import datetime
from typing import Optional

logger = logging.getLogger(__name__)


class DatabaseIdempotencyTracker:
    """
    Django database-based idempotency tracker.

    Uses ProcessedOrder model to track processed orders in the database.
    This is production-ready and supports distributed workers.
    """

    def __init__(self):
        """Initialize database idempotency tracker."""
        # Import here to avoid Django setup issues
        from shopify_connector.models.django_models import ProcessedOrder
        self.model = ProcessedOrder

    def is_processed(self, order_id: str) -> bool:
        """
        Check if an order has been processed successfully.

        Args:
            order_id: Shopify order ID to check

        Returns:
            True if order was already processed successfully
        """
        try:
            return self.model.is_processed(order_id)
        except Exception as e:
            logger.error(f"Error checking if order {order_id} is processed: {e}")
            # Fail open - assume not processed to avoid blocking
            return False

    def mark_processed(
        self,
        order_id: str,
        order_number: str = "",
        status: str = "SUCCESS",
        shopify_created_at: Optional[datetime] = None,
        error_message: str = "",
        retry_count: int = 0
    ):
        """
        Mark an order as processed.

        Args:
            order_id: Shopify order ID
            order_number: Order number (e.g., #1001)
            status: Processing status (SUCCESS, FAILED, FILTERED, SKIPPED)
            shopify_created_at: When order was created in Shopify
            error_message: Error message if processing failed
            retry_count: Number of retry attempts
        """
        try:
            self.model.mark_processed(
                shopify_order_id=order_id,
                order_number=order_number or f"#{order_id}",
                status=status,
                shopify_created_at=shopify_created_at,
                error_message=error_message,
                retry_count=retry_count
            )
            logger.debug(f"Marked order {order_id} as {status}")
        except Exception as e:
            logger.error(f"Error marking order {order_id} as processed: {e}")
            # Don't raise - this shouldn't block order processing

    def mark_failed(
        self,
        order_id: str,
        order_number: str,
        error_message: str,
        shopify_created_at: Optional[datetime] = None,
        retry_count: int = 0
    ):
        """
        Mark an order as failed.

        Args:
            order_id: Shopify order ID
            order_number: Order number
            error_message: Error message
            shopify_created_at: When order was created in Shopify
            retry_count: Number of retry attempts
        """
        self.mark_processed(
            order_id=order_id,
            order_number=order_number,
            status="FAILED",
            shopify_created_at=shopify_created_at,
            error_message=error_message,
            retry_count=retry_count
        )

    def mark_filtered(
        self,
        order_id: str,
        order_number: str,
        reason: str = "",
        shopify_created_at: Optional[datetime] = None
    ):
        """
        Mark an order as filtered (by tags).

        Args:
            order_id: Shopify order ID
            order_number: Order number
            reason: Reason for filtering
            shopify_created_at: When order was created in Shopify
        """
        self.mark_processed(
            order_id=order_id,
            order_number=order_number,
            status="FILTERED",
            shopify_created_at=shopify_created_at,
            error_message=reason
        )

    def mark_skipped(
        self,
        order_id: str,
        order_number: str,
        reason: str = "",
        shopify_created_at: Optional[datetime] = None
    ):
        """
        Mark an order as skipped (no items to process).

        Args:
            order_id: Shopify order ID
            order_number: Order number
            reason: Reason for skipping
            shopify_created_at: When order was created in Shopify
        """
        self.mark_processed(
            order_id=order_id,
            order_number=order_number,
            status="SKIPPED",
            shopify_created_at=shopify_created_at,
            error_message=reason
        )

    def get_processed_count(self) -> int:
        """Get total count of processed orders."""
        try:
            return self.model.objects.count()
        except Exception as e:
            logger.error(f"Error getting processed count: {e}")
            return 0

    def get_success_count(self) -> int:
        """Get count of successfully processed orders."""
        try:
            return self.model.objects.filter(
                status=self.model.ProcessingStatus.SUCCESS
            ).count()
        except Exception as e:
            logger.error(f"Error getting success count: {e}")
            return 0

    def clear(self):
        """
        Clear all processed orders (use with caution!).

        This is useful for testing or resetting the system.
        """
        try:
            count = self.model.objects.all().delete()[0]
            logger.warning(f"Cleared {count} processed orders from database")
        except Exception as e:
            logger.error(f"Error clearing processed orders: {e}")
