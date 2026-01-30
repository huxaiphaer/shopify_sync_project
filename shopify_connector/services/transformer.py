"""Transform Shopify orders to everstox format."""
import logging
from datetime import datetime
from typing import Any, Optional
from uuid import UUID, uuid4

from shopify_connector.config import settings
from shopify_connector.models.everstox import (
    BillingAddress,
    CustomAttribute,
    EverstoxOrder,
    OrderItem,
    PriceInfo,
    Product,
    ShippingAddress,
)
from shopify_connector.utils.tag_handler import TagHandler

logger = logging.getLogger(__name__)


class OrderTransformer:
    """Transforms Shopify orders to everstox format."""

    def __init__(self):
        """Initialize transformer."""
        self.tag_handler = TagHandler()
        # Use a placeholder UUID for shop instance - in production this would be configured
        self.shop_instance_id = UUID(settings.everstox_shop_id) if self._is_valid_uuid(
            settings.everstox_shop_id
        ) else uuid4()

    @staticmethod
    def _is_valid_uuid(value: str) -> bool:
        """Check if string is a valid UUID."""
        try:
            UUID(value)
            return True
        except (ValueError, AttributeError):
            return False

    def _parse_money_set(self, money_set: Optional[dict[str, Any]]) -> dict[str, Any]:
        """Extract amount and currency from Shopify money set."""
        if not money_set or "shopMoney" not in money_set:
            return {"amount": 0.0, "currency": "USD"}

        shop_money = money_set["shopMoney"]
        return {
            "amount": float(shop_money.get("amount", 0.0)),
            "currency": shop_money.get("currencyCode", "USD"),
        }

    def _transform_address(
        self, shopify_address: Optional[dict[str, Any]], address_type: str
    ) -> Optional[ShippingAddress | BillingAddress]:
        """Transform Shopify address to everstox format."""
        if not shopify_address:
            logger.warning(f"Missing {address_type} address")
            return None

        common_fields = {
            "first_name": shopify_address.get("firstName", ""),
            "last_name": shopify_address.get("lastName", ""),
            "country_code": shopify_address.get("countryCode", ""),
            "city": shopify_address.get("city", ""),
            "zip": shopify_address.get("zip", ""),
            "address_1": shopify_address.get("address1", ""),
            "address_2": shopify_address.get("address2"),
            "company": shopify_address.get("company"),
            "phone": shopify_address.get("phone"),
            "country": shopify_address.get("country"),
            "province_code": shopify_address.get("provinceCode"),
            "province": shopify_address.get("province"),
            "longitude": shopify_address.get("longitude"),
            "latitude": shopify_address.get("latitude"),
        }

        if address_type == "shipping":
            return ShippingAddress(**common_fields)
        else:
            return BillingAddress(**common_fields)

    def _calculate_price_info(
        self,
        quantity: int,
        unit_price: dict[str, Any],
        discounted_price: dict[str, Any],
        tax_lines: list[dict[str, Any]],
        currency: str,
    ) -> PriceInfo:
        """
        Calculate price information for line item.

        Assumptions:
        - Original price is gross (including tax)
        - We calculate net by subtracting tax
        - Tax rate is from tax_lines
        """
        original_amount = float(unit_price.get("amount", 0.0))
        discounted_amount = float(discounted_price.get("amount", 0.0))

        # Calculate totals for the quantity
        total_original = original_amount * quantity
        total_discounted = discounted_amount * quantity
        total_discount = total_original - total_discounted

        # Calculate tax
        total_tax = 0.0
        tax_rate = 0.0
        for tax_line in tax_lines:
            rate = float(tax_line.get("rate", 0.0))
            tax_amount_data = self._parse_money_set(tax_line.get("priceSet"))
            total_tax += tax_amount_data["amount"] * quantity
            tax_rate = max(tax_rate, rate)  # Use highest tax rate

        # Calculate net price (price after discount, before tax)
        # Assumption: Shopify prices are tax-inclusive in many cases
        # We'll calculate net as: gross - tax
        price_net = total_discounted - total_tax

        return PriceInfo(
            currency=currency,
            price_net_after_discount=round(price_net, 2),
            tax_amount=round(total_tax, 2),
            tax_rate=round(tax_rate, 4),
            price=round(total_discounted, 2),  # Total price including tax
            tax=round(total_tax, 2),
            discount=round(total_discount, 2),
            discount_gross=round(total_discount, 2),
        )

    def _transform_line_items(
        self, shopify_line_items: dict[str, Any], currency: str
    ) -> list[OrderItem]:
        """
        Transform Shopify line items to everstox order items.

        For partially fulfilled orders:
        - We only include unfulfilled quantities (fulfillableQuantity)
        - This ensures we only send items that still need to be fulfilled
        """
        order_items = []
        edges = shopify_line_items.get("edges", [])

        for edge in edges:
            node = edge.get("node", {})

            # Get fulfillable quantity (unfulfilled items)
            fulfillable_qty = node.get("fulfillableQuantity", 0)

            # Skip items that are already fully fulfilled
            if fulfillable_qty <= 0:
                logger.debug(
                    f"Skipping line item '{node.get('name')}' - already fulfilled"
                )
                continue

            sku = node.get("sku")
            if not sku:
                logger.warning(
                    f"Line item '{node.get('name')}' has no SKU, using ID as fallback"
                )
                sku = node.get("id", "NO_SKU")

            # Parse prices
            unit_price = self._parse_money_set(node.get("originalUnitPriceSet"))
            discounted_price = self._parse_money_set(node.get("discountedUnitPriceSet"))
            tax_lines = node.get("taxLines", [])

            # Calculate price info for the fulfillable quantity
            price_info = self._calculate_price_info(
                fulfillable_qty, unit_price, discounted_price, tax_lines, currency
            )

            order_item = OrderItem(
                quantity=fulfillable_qty,
                product=Product(sku=sku),
                price_set=[price_info],
                custom_attributes=[
                    CustomAttribute(
                        attribute_key="shopify_line_item_id", attribute_value=node.get("id", "")
                    ),
                    CustomAttribute(
                        attribute_key="product_title", attribute_value=node.get("title", "")
                    ),
                ],
            )
            order_items.append(order_item)

        return order_items

    def _calculate_shipping_price(
        self, shopify_order: dict[str, Any], currency: str
    ) -> PriceInfo:
        """Calculate shipping price information."""
        shipping_data = self._parse_money_set(shopify_order.get("totalShippingPriceSet"))
        shipping_amount = shipping_data["amount"]

        # For shipping tax, we'll make a simplification
        # In a real scenario, you'd need to parse shipping-specific tax lines
        total_tax_data = self._parse_money_set(shopify_order.get("totalTaxSet"))
        total_tax = total_tax_data["amount"]

        # Approximate shipping tax (this is a simplification)
        # Ideally, Shopify should provide shipping-specific tax
        total_data = self._parse_money_set(shopify_order.get("totalPriceSet"))
        subtotal_data = self._parse_money_set(shopify_order.get("subtotalPriceSet"))

        # Rough approximation of shipping tax ratio
        if shipping_amount > 0:
            tax_rate = total_tax / total_data["amount"] if total_data["amount"] > 0 else 0
            shipping_tax = shipping_amount * tax_rate
        else:
            shipping_tax = 0
            tax_rate = 0

        shipping_net = shipping_amount - shipping_tax

        return PriceInfo(
            currency=currency,
            price_net_after_discount=round(shipping_net, 2),
            tax_amount=round(shipping_tax, 2),
            tax_rate=round(tax_rate, 4),
            price=round(shipping_amount, 2),
            tax=round(shipping_tax, 2),
            discount=0.0,
            discount_gross=0.0,
        )

    def transform(self, shopify_order: dict[str, Any]) -> Optional[EverstoxOrder]:
        """
        Transform a Shopify order to everstox format.

        Args:
            shopify_order: Shopify order data from GraphQL

        Returns:
            EverstoxOrder or None if transformation fails
        """
        try:
            # Extract basic info
            order_number = shopify_order.get("name", "")
            order_id = shopify_order.get("legacyResourceId", shopify_order.get("id", ""))
            tags = shopify_order.get("tags", [])

            # Parse priority from tags
            priority = self.tag_handler.parse_priority(tags)

            # Get currency from first money set
            currency_data = self._parse_money_set(shopify_order.get("totalPriceSet"))
            currency = currency_data["currency"]

            # Transform addresses
            shipping_address = self._transform_address(
                shopify_order.get("shippingAddress"), "shipping"
            )
            billing_address = self._transform_address(
                shopify_order.get("billingAddress"), "billing"
            )

            if not shipping_address or not billing_address:
                logger.error(f"Order {order_number} missing required addresses")
                return None

            # Transform line items (only unfulfilled quantities)
            order_items = self._transform_line_items(
                shopify_order.get("lineItems", {}), currency
            )

            if not order_items:
                logger.warning(
                    f"Order {order_number} has no unfulfilled items after transformation, skipping"
                )
                return None

            # Calculate shipping price
            shipping_price = self._calculate_shipping_price(shopify_order, currency)

            # Transform custom attributes
            custom_attributes = [
                CustomAttribute(attribute_key=attr["key"], attribute_value=attr["value"])
                for attr in shopify_order.get("customAttributes", [])
            ]

            # Add Shopify order ID as custom attribute
            custom_attributes.append(
                CustomAttribute(attribute_key="shopify_order_id", attribute_value=str(order_id))
            )

            # Parse order date
            order_date = datetime.fromisoformat(
                shopify_order.get("createdAt", "").replace("Z", "+00:00")
            )

            # Build everstox order
            everstox_order = EverstoxOrder(
                shop_instance_id=self.shop_instance_id,
                order_number=order_number,
                order_date=order_date,
                customer_email=shopify_order.get("email", "no-email@example.com"),
                financial_status=shopify_order.get("displayFinancialStatus", "PAID"),
                order_priority=priority,
                shipping_address=shipping_address,
                billing_address=billing_address,
                shipping_price=shipping_price,
                custom_attributes=custom_attributes,
                order_items=order_items,
                # Optional fields with placeholders
                payment_method_name="SHOPIFY_PAYMENT",
                order_type="ECOMMERCE",
            )

            logger.info(
                f"Successfully transformed order {order_number} with {len(order_items)} items"
            )
            return everstox_order

        except Exception as e:
            logger.error(f"Error transforming order: {e}", exc_info=True)
            return None
