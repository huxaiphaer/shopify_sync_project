"""everstox API client for sending orders (dry-run mode)."""
import json
import logging
from typing import Optional

import httpx

from shopify_connector.config import settings
from shopify_connector.models.everstox import EverstoxOrder

logger = logging.getLogger(__name__)


class EverstoxClient:
    """Client for sending orders to everstox API."""

    def __init__(self):
        """Initialize everstox client."""
        self.api_url = settings.everstox_api_url
        self.shop_id = settings.everstox_shop_id
        self.dry_run = settings.dry_run

    def get_endpoint_url(self) -> str:
        """Get the everstox orders endpoint URL."""
        return f"{self.api_url}/shops/{self.shop_id}/orders"

    def prepare_request(self, order: EverstoxOrder) -> dict:
        """
        Prepare the HTTP request for sending an order.

        Args:
            order: The everstox order to send

        Returns:
            Dictionary with request details
        """
        url = self.get_endpoint_url()
        payload = order.model_dump(mode="json", exclude_none=True)

        # Convert datetime objects to ISO format strings
        def convert_datetimes(obj):
            if isinstance(obj, dict):
                return {k: convert_datetimes(v) for k, v in obj.items()}
            elif isinstance(obj, list):
                return [convert_datetimes(item) for item in obj]
            elif hasattr(obj, 'isoformat'):
                return obj.isoformat()
            return obj

        payload = convert_datetimes(payload)

        return {
            "method": "POST",
            "url": url,
            "headers": {
                "Content-Type": "application/json",
                # In production, add authentication headers here
                # "Authorization": f"Bearer {api_token}",
            },
            "payload": payload,
        }

    async def send_order(self, order: EverstoxOrder) -> dict:
        """
        Send an order to everstox API.

        In dry-run mode, this only logs the request without sending it.

        Args:
            order: The everstox order to send

        Returns:
            Response data or dry-run confirmation
        """
        request_details = self.prepare_request(order)

        if self.dry_run:
            logger.info("=" * 80)
            logger.info("DRY RUN - Order would be sent to everstox")
            logger.info("=" * 80)
            logger.info(f"URL: {request_details['url']}")
            logger.info(f"Method: {request_details['method']}")
            logger.info(f"Headers: {json.dumps(request_details['headers'], indent=2)}")
            logger.info("Payload:")
            logger.info(json.dumps(request_details['payload'], indent=2))
            logger.info("=" * 80)

            return {
                "status": "dry_run",
                "message": "Request prepared but not sent (dry-run mode)",
                "order_number": order.order_number,
            }
        else:
            # In production mode, actually send the request
            try:
                async with httpx.AsyncClient(timeout=30.0) as client:
                    response = await client.post(
                        request_details["url"],
                        json=request_details["payload"],
                        headers=request_details["headers"],
                    )
                    response.raise_for_status()

                    logger.info(
                        f"Successfully sent order {order.order_number} to everstox "
                        f"(status: {response.status_code})"
                    )

                    return {
                        "status": "sent",
                        "status_code": response.status_code,
                        "order_number": order.order_number,
                        "response": response.json(),
                    }

            except httpx.HTTPError as e:
                logger.error(f"Error sending order {order.order_number} to everstox: {e}")
                return {
                    "status": "error",
                    "error": str(e),
                    "order_number": order.order_number,
                }
