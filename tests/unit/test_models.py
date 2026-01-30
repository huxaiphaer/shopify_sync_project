"""Unit tests for Pydantic models."""
import pytest
from datetime import datetime
from uuid import uuid4

from pydantic import ValidationError

from shopify_connector.models.everstox import (
    EverstoxOrder,
    ShippingAddress,
    BillingAddress,
    OrderItem,
    Product,
    PriceInfo,
    CustomAttribute,
    AddressType,
)


@pytest.mark.unit
class TestEverstoxModels:
    """Test Pydantic model validation."""

    def test_shipping_address_valid(self):
        """Test valid shipping address creation."""
        address = ShippingAddress(
            first_name="John",
            last_name="Doe",
            country_code="US",
            city="New York",
            zip="10001",
            address_1="123 Main St",
        )
        assert address.first_name == "John"
        assert address.country_code == "US"

    def test_shipping_address_missing_required(self):
        """Test that missing required fields raise validation error."""
        with pytest.raises(ValidationError):
            ShippingAddress(
                first_name="John",
                # Missing last_name, country_code, city, zip, address_1
            )

    def test_address_type_enum(self):
        """Test address type enum validation."""
        address = ShippingAddress(
            first_name="John",
            last_name="Doe",
            country_code="US",
            city="New York",
            zip="10001",
            address_1="123 Main St",
            address_type=AddressType.BUSINESS,
        )
        assert address.address_type == AddressType.BUSINESS

        # Invalid address type should fail
        with pytest.raises(ValidationError):
            ShippingAddress(
                first_name="John",
                last_name="Doe",
                country_code="US",
                city="New York",
                zip="10001",
                address_1="123 Main St",
                address_type="invalid",
            )

    def test_price_info_valid(self):
        """Test valid price info creation."""
        price = PriceInfo(
            currency="USD",
            price_net_after_discount=90.00,
            tax_amount=10.00,
            tax_rate=0.10,
            price=100.00,
            tax=10.00,
            discount=5.00,
            discount_gross=5.00,
        )
        assert price.currency == "USD"
        assert price.price == 100.00

    def test_order_item_valid(self):
        """Test valid order item creation."""
        item = OrderItem(
            quantity=2,
            product=Product(sku="TEST-SKU-001"),
            price_set=[
                PriceInfo(
                    currency="USD",
                    price_net_after_discount=90.00,
                    tax_amount=10.00,
                    tax_rate=0.10,
                    price=100.00,
                    tax=10.00,
                    discount=0.00,
                    discount_gross=0.00,
                )
            ],
        )
        assert item.quantity == 2
        assert item.product.sku == "TEST-SKU-001"

    def test_order_item_quantity_validation(self):
        """Test that quantity must be >= 1."""
        with pytest.raises(ValidationError):
            OrderItem(
                quantity=0,  # Invalid: must be >= 1
                product=Product(sku="TEST-SKU-001"),
                price_set=[
                    PriceInfo(
                        currency="USD",
                        price_net_after_discount=90.00,
                        tax_amount=10.00,
                        tax_rate=0.10,
                        price=100.00,
                        tax=10.00,
                        discount=0.00,
                        discount_gross=0.00,
                    )
                ],
            )

    def test_order_priority_validation(self):
        """Test that order priority must be 1-99."""
        shop_id = uuid4()
        base_order = {
            "shop_instance_id": shop_id,
            "order_number": "#1001",
            "order_date": datetime.utcnow(),
            "customer_email": "test@example.com",
            "financial_status": "PAID",
            "shipping_address": ShippingAddress(
                first_name="John",
                last_name="Doe",
                country_code="US",
                city="New York",
                zip="10001",
                address_1="123 Main St",
            ),
            "billing_address": BillingAddress(
                first_name="John",
                last_name="Doe",
                country_code="US",
                city="New York",
                zip="10001",
                address_1="123 Main St",
            ),
            "shipping_price": PriceInfo(
                currency="USD",
                price_net_after_discount=9.00,
                tax_amount=1.00,
                tax_rate=0.10,
                price=10.00,
                tax=1.00,
                discount=0.00,
                discount_gross=0.00,
            ),
            "order_items": [
                OrderItem(
                    quantity=1,
                    product=Product(sku="TEST"),
                    price_set=[
                        PriceInfo(
                            currency="USD",
                            price_net_after_discount=90.00,
                            tax_amount=10.00,
                            tax_rate=0.10,
                            price=100.00,
                            tax=10.00,
                            discount=0.00,
                            discount_gross=0.00,
                        )
                    ],
                )
            ],
        }

        # Valid priority
        order1 = EverstoxOrder(**base_order, order_priority=50)
        assert order1.order_priority == 50

        # Priority at boundaries
        order2 = EverstoxOrder(**base_order, order_priority=1)
        assert order2.order_priority == 1

        order3 = EverstoxOrder(**base_order, order_priority=99)
        assert order3.order_priority == 99

        # Invalid priority (out of range)
        with pytest.raises(ValidationError):
            EverstoxOrder(**base_order, order_priority=0)

        with pytest.raises(ValidationError):
            EverstoxOrder(**base_order, order_priority=100)

    def test_custom_attribute(self):
        """Test custom attribute model."""
        attr = CustomAttribute(attribute_key="gift_message", attribute_value="Happy Birthday!")
        assert attr.attribute_key == "gift_message"
        assert attr.attribute_value == "Happy Birthday!"

    def test_everstox_order_email_validation(self):
        """Test that email field is validated."""
        shop_id = uuid4()

        with pytest.raises(ValidationError):
            EverstoxOrder(
                shop_instance_id=shop_id,
                order_number="#1001",
                order_date=datetime.utcnow(),
                customer_email="invalid-email",  # Invalid email format
                financial_status="PAID",
                shipping_address=ShippingAddress(
                    first_name="John",
                    last_name="Doe",
                    country_code="US",
                    city="New York",
                    zip="10001",
                    address_1="123 Main St",
                ),
                billing_address=BillingAddress(
                    first_name="John",
                    last_name="Doe",
                    country_code="US",
                    city="New York",
                    zip="10001",
                    address_1="123 Main St",
                ),
                shipping_price=PriceInfo(
                    currency="USD",
                    price_net_after_discount=9.00,
                    tax_amount=1.00,
                    tax_rate=0.10,
                    price=10.00,
                    tax=1.00,
                    discount=0.00,
                    discount_gross=0.00,
                ),
                order_items=[],
            )
