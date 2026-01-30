"""Django models for shopify_connector app."""
from django.db import models
from django.utils import timezone
from django_extensions.db.models import TimeStampedModel
from model_utils.models import SoftDeletableModel


class ProcessedOrder(TimeStampedModel, SoftDeletableModel):
    """
    Track processed Shopify orders for idempotency.

    Inherits from:
    - TimeStampedModel: Automatically adds 'created' and 'modified' timestamp fields
    - SoftDeletableModel: Enables soft deletion (is_removed field + removed_at timestamp)
    """

    # Shopify order ID (legacyResourceId)
    shopify_order_id = models.CharField(
        max_length=100,
        unique=True,
        db_index=True,
        help_text="Shopify order ID (legacyResourceId)"
    )

    # Order metadata
    order_number = models.CharField(
        max_length=50,
        help_text="Shopify order number (e.g., #1001)"
    )

    # Processing status
    class ProcessingStatus(models.TextChoices):
        SUCCESS = "SUCCESS", "Successfully processed"
        FAILED = "FAILED", "Processing failed"
        FILTERED = "FILTERED", "Filtered by tags"
        SKIPPED = "SKIPPED", "Skipped (no items to process)"

    status = models.CharField(
        max_length=20,
        choices=ProcessingStatus.choices,
        default=ProcessingStatus.SUCCESS
    )

    # Timestamps
    processed_at = models.DateTimeField(
        default=timezone.now,
        db_index=True,
        help_text="When the order was processed"
    )
    shopify_created_at = models.DateTimeField(
        null=True,
        blank=True,
        help_text="When the order was created in Shopify"
    )

    # Additional metadata
    error_message = models.TextField(
        blank=True,
        help_text="Error message if processing failed"
    )
    retry_count = models.IntegerField(
        default=0,
        help_text="Number of times processing was retried"
    )

    class Meta:
        verbose_name = "Processed Order"
        verbose_name_plural = "Processed Orders"
        ordering = ["-processed_at"]
        indexes = [
            models.Index(fields=["-processed_at"]),
            models.Index(fields=["status"]),
            models.Index(fields=["shopify_order_id", "status"]),
        ]

    def __str__(self):
        return f"{self.order_number} ({self.shopify_order_id}) - {self.status}"

    @classmethod
    def is_processed(cls, shopify_order_id: str) -> bool:
        """
        Check if an order has already been processed.

        Args:
            shopify_order_id: Shopify order ID to check

        Returns:
            True if order was already processed successfully
        """
        return cls.objects.filter(
            shopify_order_id=shopify_order_id,
            status=cls.ProcessingStatus.SUCCESS
        ).exists()

    @classmethod
    def mark_processed(
        cls,
        shopify_order_id: str,
        order_number: str,
        status: str = "SUCCESS",
        shopify_created_at=None,
        error_message: str = "",
        retry_count: int = 0
    ):
        """
        Mark an order as processed.

        Args:
            shopify_order_id: Shopify order ID
            order_number: Order number (e.g., #1001)
            status: Processing status
            shopify_created_at: When order was created in Shopify
            error_message: Error message if failed
            retry_count: Number of retries

        Returns:
            ProcessedOrder instance
        """
        obj, created = cls.objects.update_or_create(
            shopify_order_id=shopify_order_id,
            defaults={
                "order_number": order_number,
                "status": status,
                "shopify_created_at": shopify_created_at,
                "error_message": error_message,
                "retry_count": retry_count,
                "processed_at": timezone.now(),
            }
        )
        return obj
