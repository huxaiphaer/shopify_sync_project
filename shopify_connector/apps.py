"""Django app configuration for shopify_connector."""
from django.apps import AppConfig


class ShopifyConnectorConfig(AppConfig):
    """Configuration for the Shopify Connector Django app."""

    default_auto_field = "django.db.models.BigAutoField"
    name = "shopify_connector"
    verbose_name = "Shopify to everstox Connector"

    def ready(self):
        """Initialize app when Django starts."""
        # Import signals or setup code here if needed
        pass
