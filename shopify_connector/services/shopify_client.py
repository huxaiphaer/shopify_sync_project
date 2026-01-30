"""Shopify GraphQL client wrapper with pagination and throttling."""
import asyncio
import logging
import time
from datetime import datetime, timedelta
from typing import Any, AsyncGenerator, Optional

import httpx

from shopify_connector.config import settings

logger = logging.getLogger(__name__)


class ShopifyClient:
    """Shopify GraphQL client with built-in pagination and throttling."""

    def __init__(self):
        """Initialize the Shopify client."""
        self.shop_url = settings.shopify_shop_url
        self.api_token = settings.shopify_api_token
        self.graphql_url = settings.shopify_graphql_url
        self.headers = {
            "Content-Type": "application/json",
            "X-Shopify-Access-Token": self.api_token,
        }
        self.max_retries = settings.max_retries
        self.initial_backoff = settings.initial_backoff
        self.max_backoff = settings.max_backoff

    async def _execute_query(
        self, query: str, variables: dict[str, Any], retry_count: int = 0
    ) -> dict[str, Any]:
        """Execute a GraphQL query with retry and backoff logic."""
        async with httpx.AsyncClient(timeout=30.0) as client:
            try:
                response = await client.post(
                    self.graphql_url,
                    json={"query": query, "variables": variables},
                    headers=self.headers,
                )

                # Check for rate limiting
                if response.status_code == 429:
                    retry_after = int(response.headers.get("Retry-After", 2))
                    logger.warning(
                        f"Rate limited. Waiting {retry_after} seconds before retry..."
                    )
                    await asyncio.sleep(retry_after)
                    return await self._execute_query(query, variables, retry_count)

                response.raise_for_status()
                data = response.json()

                # Check for GraphQL errors
                if "errors" in data:
                    logger.error(f"GraphQL errors: {data['errors']}")

                    # Check for throttling in errors
                    for error in data.get("errors", []):
                        if "THROTTLED" in str(error):
                            if retry_count < self.max_retries:
                                backoff = min(
                                    self.initial_backoff * (2**retry_count), self.max_backoff
                                )
                                logger.warning(
                                    f"Throttled. Retrying in {backoff} seconds (attempt {retry_count + 1}/{self.max_retries})"
                                )
                                await asyncio.sleep(backoff)
                                return await self._execute_query(
                                    query, variables, retry_count + 1
                                )
                    raise Exception(f"GraphQL errors: {data['errors']}")

                # Log throttle status from extensions
                if "extensions" in data:
                    throttle_status = data["extensions"].get("cost", {})
                    if throttle_status:
                        logger.debug(
                            f"GraphQL cost - Requested: {throttle_status.get('requestedQueryCost')}, "
                            f"Available: {throttle_status.get('throttleStatus', {}).get('currentlyAvailable')}, "
                            f"Restore rate: {throttle_status.get('throttleStatus', {}).get('restoreRate')}"
                        )

                return data

            except httpx.HTTPError as e:
                if retry_count < self.max_retries:
                    backoff = min(self.initial_backoff * (2**retry_count), self.max_backoff)
                    logger.warning(
                        f"HTTP error: {e}. Retrying in {backoff} seconds (attempt {retry_count + 1}/{self.max_retries})"
                    )
                    await asyncio.sleep(backoff)
                    return await self._execute_query(query, variables, retry_count + 1)
                raise

    async def fetch_orders(
        self, since_date: Optional[datetime] = None
    ) -> AsyncGenerator[dict[str, Any], None]:
        """
        Fetch orders with pagination.

        Args:
            since_date: Fetch orders created after this date (defaults to 14 days ago)

        Yields:
            Order nodes from Shopify
        """
        if since_date is None:
            since_date = datetime.utcnow() - timedelta(days=settings.days_lookback)

        # Build query filter for paid and not fully fulfilled orders
        # Shopify query format: created_at:>='YYYY-MM-DD' AND financial_status:paid AND fulfillment_status:partial
        query_filter = (
            f"created_at:>='{since_date.strftime('%Y-%m-%d')}' AND "
            f"financial_status:paid AND "
            f"(fulfillment_status:partial OR fulfillment_status:unfulfilled)"
        )

        logger.info(f"Fetching orders with filter: {query_filter}")

        # GraphQL query
        query = """
        query GetOrders($query: String!, $first: Int!, $after: String) {
          orders(query: $query, first: $first, after: $after) {
            pageInfo {
              hasNextPage
              endCursor
            }
            edges {
              node {
                id
                name
                legacyResourceId
                createdAt
                updatedAt
                email
                tags
                displayFinancialStatus
                displayFulfillmentStatus
                totalPriceSet {
                  shopMoney {
                    amount
                    currencyCode
                  }
                }
                subtotalPriceSet {
                  shopMoney {
                    amount
                    currencyCode
                  }
                }
                totalShippingPriceSet {
                  shopMoney {
                    amount
                    currencyCode
                  }
                }
                totalTaxSet {
                  shopMoney {
                    amount
                    currencyCode
                  }
                }
                totalDiscountsSet {
                  shopMoney {
                    amount
                    currencyCode
                  }
                }
                shippingAddress {
                  firstName
                  lastName
                  address1
                  address2
                  city
                  province
                  provinceCode
                  country
                  countryCode
                  zip
                  phone
                  company
                  latitude
                  longitude
                }
                billingAddress {
                  firstName
                  lastName
                  address1
                  address2
                  city
                  province
                  provinceCode
                  country
                  countryCode
                  zip
                  phone
                  company
                  latitude
                  longitude
                }
                lineItems(first: 100) {
                  edges {
                    node {
                      id
                      name
                      quantity
                      sku
                      title
                      variantTitle
                      fulfillableQuantity
                      fulfillmentStatus
                      originalUnitPriceSet {
                        shopMoney {
                          amount
                          currencyCode
                        }
                      }
                      discountedUnitPriceSet {
                        shopMoney {
                          amount
                          currencyCode
                        }
                      }
                      taxLines {
                        title
                        rate
                        priceSet {
                          shopMoney {
                            amount
                            currencyCode
                          }
                        }
                      }
                    }
                  }
                }
                customAttributes {
                  key
                  value
                }
              }
            }
          }
        }
        """

        cursor = None
        has_next_page = True

        while has_next_page:
            variables = {
                "query": query_filter,
                "first": settings.max_page_size,
                "after": cursor,
            }

            result = await self._execute_query(query, variables)

            if "data" not in result or "orders" not in result["data"]:
                logger.error(f"Unexpected response structure: {result}")
                break

            orders_data = result["data"]["orders"]
            edges = orders_data.get("edges", [])

            logger.info(f"Fetched {len(edges)} orders in this page")

            for edge in edges:
                yield edge["node"]

            # Check for next page
            page_info = orders_data.get("pageInfo", {})
            has_next_page = page_info.get("hasNextPage", False)
            cursor = page_info.get("endCursor")

            if has_next_page:
                logger.debug(f"More pages available. Next cursor: {cursor}")
                # Small delay to be respectful to API
                await asyncio.sleep(0.5)
            else:
                logger.info("No more pages to fetch")
