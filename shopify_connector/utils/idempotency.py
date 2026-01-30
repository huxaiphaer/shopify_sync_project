"""Idempotency tracking to prevent duplicate order processing."""
import json
import logging
from datetime import datetime
from pathlib import Path
from typing import Set

from shopify_connector.config import settings

logger = logging.getLogger(__name__)


class IdempotencyTracker:
    """Tracks processed orders to ensure idempotency."""

    def __init__(self, storage_path: str = None):
        """
        Initialize idempotency tracker.

        Args:
            storage_path: Path to store processed order IDs
        """
        self.storage_path = Path(storage_path or settings.processed_orders_file)
        self.processed_orders: Set[str] = self._load_processed_orders()

    def _load_processed_orders(self) -> Set[str]:
        """Load previously processed order IDs from storage."""
        if not self.storage_path.exists():
            logger.info("No existing processed orders file found, starting fresh")
            return set()

        try:
            with open(self.storage_path, "r") as f:
                data = json.load(f)
                processed = set(data.get("processed_orders", []))
                logger.info(f"Loaded {len(processed)} previously processed orders")
                return processed
        except Exception as e:
            logger.error(f"Error loading processed orders: {e}")
            return set()

    def _save_processed_orders(self):
        """Save processed order IDs to storage."""
        try:
            data = {
                "processed_orders": list(self.processed_orders),
                "last_updated": datetime.utcnow().isoformat(),
            }
            with open(self.storage_path, "w") as f:
                json.dump(data, f, indent=2)
            logger.debug(f"Saved {len(self.processed_orders)} processed orders")
        except Exception as e:
            logger.error(f"Error saving processed orders: {e}")

    def is_processed(self, order_id: str) -> bool:
        """
        Check if an order has been processed.

        Args:
            order_id: The order ID to check

        Returns:
            True if order was already processed, False otherwise
        """
        return order_id in self.processed_orders

    def mark_processed(self, order_id: str):
        """
        Mark an order as processed.

        Args:
            order_id: The order ID to mark as processed
        """
        self.processed_orders.add(order_id)
        self._save_processed_orders()
        logger.debug(f"Marked order {order_id} as processed")

    def get_processed_count(self) -> int:
        """Get the number of processed orders."""
        return len(self.processed_orders)

    def clear(self):
        """Clear all processed orders (use with caution)."""
        self.processed_orders.clear()
        self._save_processed_orders()
        logger.warning("Cleared all processed orders")
