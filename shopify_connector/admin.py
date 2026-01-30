"""Django admin configuration for shopify_connector."""
from django.contrib import admin
from django.utils.html import format_html

from .models.django_models import ProcessedOrder


@admin.register(ProcessedOrder)
class ProcessedOrderAdmin(admin.ModelAdmin):
    """Admin interface for ProcessedOrder model."""

    list_display = [
        "order_number",
        "shopify_order_id",
        "status_badge",
        "processed_at",
        "shopify_created_at",
        "retry_count",
    ]

    list_filter = [
        "status",
        "processed_at",
        "shopify_created_at",
    ]

    search_fields = [
        "shopify_order_id",
        "order_number",
        "error_message",
    ]

    readonly_fields = [
        "shopify_order_id",
        "order_number",
        "status",
        "processed_at",
        "shopify_created_at",
        "error_message",
        "retry_count",
    ]

    date_hierarchy = "processed_at"

    def status_badge(self, obj):
        """Display status with color coding."""
        colors = {
            "SUCCESS": "green",
            "FAILED": "red",
            "FILTERED": "orange",
            "SKIPPED": "gray",
        }
        color = colors.get(obj.status, "black")
        return format_html(
            '<span style="color: {}; font-weight: bold;">{}</span>',
            color,
            obj.get_status_display()
        )
    status_badge.short_description = "Status"

    def has_add_permission(self, request):
        """Disable manual creation of processed orders."""
        return False

    def has_delete_permission(self, request, obj=None):
        """Allow deletion (for cleanup)."""
        return True
