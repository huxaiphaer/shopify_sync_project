"""Integration tests for order transformation."""
import pytest

from shopify_connector.services.transformer import OrderTransformer


@pytest.mark.integration
class TestOrderTransformer:
    """Test order transformation from Shopify to everstox format."""

    def test_transform_complete_order(self, sample_shopify_order, mock_settings):
        """Test transforming a complete Shopify order."""
        transformer = OrderTransformer()
        everstox_order = transformer.transform(sample_shopify_order)

        assert everstox_order is not None
        assert everstox_order.order_number == "#1001"
        assert everstox_order.customer_email == "customer@example.com"
        assert everstox_order.financial_status == "PAID"
        assert everstox_order.order_priority == 50

        # Check addresses
        assert everstox_order.shipping_address.first_name == "John"
        assert everstox_order.shipping_address.last_name == "Doe"
        assert everstox_order.shipping_address.country_code == "US"

        # Check line items
        assert len(everstox_order.order_items) == 1
        assert everstox_order.order_items[0].quantity == 2
        assert everstox_order.order_items[0].product.sku == "TEST-SKU-001"

        # Check custom attributes
        assert len(everstox_order.custom_attributes) >= 1
        # Should have Shopify order ID
        order_id_attr = next(
            (a for a in everstox_order.custom_attributes if a.attribute_key == "shopify_order_id"),
            None,
        )
        assert order_id_attr is not None

    def test_transform_partially_fulfilled_order(
        self, sample_partially_fulfilled_order, mock_settings
    ):
        """Test that only unfulfilled quantities are included."""
        transformer = OrderTransformer()
        everstox_order = transformer.transform(sample_partially_fulfilled_order)

        assert everstox_order is not None
        # Should only have 1 item (unfulfillableQuantity)
        assert len(everstox_order.order_items) == 1
        assert everstox_order.order_items[0].quantity == 1  # Not 2!

    def test_transform_order_no_priority(self, sample_order_no_priority, mock_settings):
        """Test transforming order without priority tags."""
        transformer = OrderTransformer()
        everstox_order = transformer.transform(sample_order_no_priority)

        assert everstox_order is not None
        assert everstox_order.order_priority is None

    def test_transform_order_missing_addresses(self, sample_shopify_order, mock_settings):
        """Test that orders without addresses fail transformation."""
        transformer = OrderTransformer()

        # Remove shipping address
        order_no_shipping = sample_shopify_order.copy()
        order_no_shipping["shippingAddress"] = None

        result = transformer.transform(order_no_shipping)
        assert result is None  # Should fail

    def test_transform_order_no_line_items(self, sample_shopify_order, mock_settings):
        """Test that orders without line items fail transformation."""
        transformer = OrderTransformer()

        order_no_items = sample_shopify_order.copy()
        order_no_items["lineItems"] = {"edges": []}

        result = transformer.transform(order_no_items)
        assert result is None  # Should return None if no items

    def test_transform_order_all_items_fulfilled(self, sample_shopify_order, mock_settings):
        """Test that orders with all items fulfilled return None."""
        transformer = OrderTransformer()

        order_fulfilled = sample_shopify_order.copy()
        # Set fulfillableQuantity to 0 (all fulfilled)
        order_fulfilled["lineItems"]["edges"][0]["node"]["fulfillableQuantity"] = 0

        result = transformer.transform(order_fulfilled)
        assert result is None  # Should return None if all items fulfilled

    def test_price_calculation(self, sample_shopify_order, mock_settings):
        """Test that prices are calculated correctly."""
        transformer = OrderTransformer()
        everstox_order = transformer.transform(sample_shopify_order)

        assert everstox_order is not None

        # Check item price
        item = everstox_order.order_items[0]
        price_info = item.price_set[0]

        assert price_info.currency == "USD"
        # 2 items * $45 = $90
        assert price_info.price == 90.00
        # Tax: 2 items * $4.50 = $9.00
        assert price_info.tax_amount == 9.00
        # Net: $90 - $9 = $81
        assert price_info.price_net_after_discount == 81.00

    def test_currency_from_shop_money(self, sample_shopify_order, mock_settings):
        """Test that shop currency is used (not presentment currency)."""
        transformer = OrderTransformer()

        # Add presentment money (should be ignored)
        order = sample_shopify_order.copy()
        order["totalPriceSet"]["presentmentMoney"] = {
            "amount": "180.00",
            "currencyCode": "EUR",
        }

        everstox_order = transformer.transform(order)
        assert everstox_order is not None

        # Should use shopMoney currency (USD), not presentmentMoney (EUR)
        assert everstox_order.shipping_price.currency == "USD"
        assert everstox_order.order_items[0].price_set[0].currency == "USD"
