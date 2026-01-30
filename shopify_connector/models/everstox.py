"""Pydantic models for everstox order payload."""
from datetime import datetime
from enum import Enum
from typing import Optional
from uuid import UUID

from pydantic import BaseModel, EmailStr, Field, field_validator


class AddressType(str, Enum):
    """Address type enumeration."""

    PRIVATE = "private"
    BUSINESS = "business"


class ShippingAddress(BaseModel):
    """Shipping address model."""

    first_name: str
    last_name: str
    country_code: str
    city: str
    zip: str
    address_1: str
    address_2: Optional[str] = None
    company: Optional[str] = None
    phone: Optional[str] = None
    title: Optional[str] = None
    country: Optional[str] = None
    province_code: Optional[str] = None
    province: Optional[str] = None
    longitude: Optional[float] = None
    latitude: Optional[float] = None
    contact_person: Optional[str] = None
    department: Optional[str] = None
    sub_department: Optional[str] = None
    address_type: Optional[AddressType] = None


class BillingAddress(BaseModel):
    """Billing address model."""

    first_name: str
    last_name: str
    country_code: str
    city: str
    zip: str
    address_1: str
    address_2: Optional[str] = None
    company: Optional[str] = None
    phone: Optional[str] = None
    title: Optional[str] = None
    country: Optional[str] = None
    province_code: Optional[str] = None
    province: Optional[str] = None
    longitude: Optional[float] = None
    latitude: Optional[float] = None
    VAT_number: Optional[str] = None
    contact_person: Optional[str] = None
    department: Optional[str] = None
    sub_department: Optional[str] = None
    address_type: Optional[AddressType] = None


class PriceInfo(BaseModel):
    """Price information model."""

    currency: str
    price_net_after_discount: float
    tax_amount: float
    tax_rate: float
    price: float
    tax: float
    discount: float
    discount_gross: float


class CustomAttribute(BaseModel):
    """Custom attribute model."""

    attribute_key: str
    attribute_value: str


class Product(BaseModel):
    """Product model."""

    sku: str


class ShipmentOption(BaseModel):
    """Shipment option model."""

    id: Optional[UUID] = None
    name: Optional[str] = None


class OrderItem(BaseModel):
    """Order item model."""

    quantity: int = Field(ge=1)
    product: Product
    shipment_options: list[ShipmentOption] = Field(default_factory=list)
    price_set: list[PriceInfo]
    custom_attributes: list[CustomAttribute] = Field(default_factory=list)
    requested_batch: Optional[str] = None
    requested_batch_expiration_date: Optional[datetime] = None
    picking_hint: Optional[str] = None
    packing_hint: Optional[str] = None


class Attachment(BaseModel):
    """Attachment model."""

    attachment_type: str
    url: Optional[str] = None
    content: Optional[str] = None
    file_name: Optional[str] = None


class EverstoxOrder(BaseModel):
    """Complete everstox order payload model."""

    shop_instance_id: UUID
    order_number: str
    order_date: datetime
    customer_email: EmailStr
    financial_status: str
    payment_method_id: Optional[UUID] = None
    payment_method_name: Optional[str] = None
    requested_warehouse_id: Optional[UUID] = None
    requested_warehouse_name: Optional[str] = None
    requested_delivery_date: Optional[datetime] = None
    order_priority: Optional[int] = Field(None, ge=1, le=99)
    picking_date: Optional[datetime] = None
    print_return_label: Optional[bool] = False
    picking_hint: Optional[str] = None
    packing_hint: Optional[str] = None
    order_type: Optional[str] = None
    shipping_address: ShippingAddress
    billing_address: BillingAddress
    shipping_price: PriceInfo
    custom_attributes: list[CustomAttribute] = Field(default_factory=list)
    order_items: list[OrderItem]
    attachments: list[Attachment] = Field(default_factory=list)

    @field_validator("order_priority")
    @classmethod
    def validate_priority(cls, v: Optional[int]) -> Optional[int]:
        """Validate order priority is in valid range."""
        if v is not None and not (1 <= v <= 99):
            raise ValueError("order_priority must be between 1 and 99")
        return v
