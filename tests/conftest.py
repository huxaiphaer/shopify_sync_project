"""Pytest configuration and shared fixtures."""
import json
from datetime import datetime
from pathlib import Path
from uuid import uuid4

import pytest


@pytest.fixture
def sample_shopify_order():
    """Sample Shopify order data for testing."""
    return {
        "id": "gid://shopify/Order/123456789",
        "legacyResourceId": "123456789",
        "name": "#1001",
        "createdAt": "2026-01-29T10:30:00Z",
        "updatedAt": "2026-01-29T10:30:00Z",
        "email": "customer@example.com",
        "tags": ["priority:50", "express"],
        "displayFinancialStatus": "PAID",
        "displayFulfillmentStatus": "UNFULFILLED",
        "totalPriceSet": {
            "shopMoney": {"amount": "150.00", "currencyCode": "USD"}
        },
        "subtotalPriceSet": {
            "shopMoney": {"amount": "130.00", "currencyCode": "USD"}
        },
        "totalShippingPriceSet": {
            "shopMoney": {"amount": "10.00", "currencyCode": "USD"}
        },
        "totalTaxSet": {
            "shopMoney": {"amount": "10.00", "currencyCode": "USD"}
        },
        "totalDiscountsSet": {
            "shopMoney": {"amount": "0.00", "currencyCode": "USD"}
        },
        "shippingAddress": {
            "firstName": "John",
            "lastName": "Doe",
            "address1": "123 Main St",
            "address2": "Apt 4",
            "city": "New York",
            "province": "New York",
            "provinceCode": "NY",
            "country": "United States",
            "countryCode": "US",
            "zip": "10001",
            "phone": "+1234567890",
            "company": "Acme Inc",
            "latitude": 40.7128,
            "longitude": -74.0060,
        },
        "billingAddress": {
            "firstName": "John",
            "lastName": "Doe",
            "address1": "123 Main St",
            "address2": "Apt 4",
            "city": "New York",
            "province": "New York",
            "provinceCode": "NY",
            "country": "United States",
            "countryCode": "US",
            "zip": "10001",
            "phone": "+1234567890",
            "company": "Acme Inc",
            "latitude": 40.7128,
            "longitude": -74.0060,
        },
        "lineItems": {
            "edges": [
                {
                    "node": {
                        "id": "gid://shopify/LineItem/111",
                        "name": "Test Product",
                        "quantity": 2,
                        "sku": "TEST-SKU-001",
                        "title": "Test Product",
                        "variantTitle": "Blue / Large",
                        "fulfillableQuantity": 2,
                        "fulfillmentStatus": "UNFULFILLED",
                        "originalUnitPriceSet": {
                            "shopMoney": {"amount": "50.00", "currencyCode": "USD"}
                        },
                        "discountedUnitPriceSet": {
                            "shopMoney": {"amount": "45.00", "currencyCode": "USD"}
                        },
                        "taxLines": [
                            {
                                "title": "VAT",
                                "rate": 0.10,
                                "priceSet": {
                                    "shopMoney": {"amount": "4.50", "currencyCode": "USD"}
                                },
                            }
                        ],
                    }
                }
            ]
        },
        "customAttributes": [
            {"key": "gift_message", "value": "Happy Birthday!"}
        ],
    }


@pytest.fixture
def sample_partially_fulfilled_order(sample_shopify_order):
    """Sample partially fulfilled Shopify order."""
    order = sample_shopify_order.copy()
    order["displayFulfillmentStatus"] = "PARTIALLY_FULFILLED"
    # 2 ordered, 1 already fulfilled, 1 remaining
    order["lineItems"]["edges"][0]["node"]["quantity"] = 2
    order["lineItems"]["edges"][0]["node"]["fulfillableQuantity"] = 1
    order["lineItems"]["edges"][0]["node"]["fulfillmentStatus"] = "PARTIAL"
    return order


@pytest.fixture
def sample_order_with_blacklisted_tags(sample_shopify_order):
    """Sample order with blacklisted tags."""
    order = sample_shopify_order.copy()
    order["tags"] = ["test", "fraud", "cancelled"]
    return order


@pytest.fixture
def sample_order_no_priority(sample_shopify_order):
    """Sample order without priority tags."""
    order = sample_shopify_order.copy()
    order["tags"] = ["standard", "domestic"]
    return order


@pytest.fixture
def temp_idempotency_file(tmp_path):
    """Temporary idempotency file for testing."""
    return tmp_path / ".test_processed_orders.json"


@pytest.fixture
def mock_settings(monkeypatch):
    """Mock settings for testing."""
    from shopify_connector import config

    # Mock the underlying string attributes, not the @property methods
    monkeypatch.setattr(config.settings, "tag_blacklist", "test,fraud,cancelled")
    monkeypatch.setattr(config.settings, "tag_whitelist", "")
    monkeypatch.setattr(config.settings, "everstox_shop_id", str(uuid4()))

    return config.settings
