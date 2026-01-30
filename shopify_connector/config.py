"""Configuration management for the Shopify-everstox connector."""
import os
from pathlib import Path
from typing import Optional

from dotenv import load_dotenv
from pydantic import Field
from pydantic_settings import BaseSettings

# Load .env file
load_dotenv()


class Settings(BaseSettings):
    """Application settings."""

    # Shopify Configuration
    shopify_shop_url: str = Field(..., env="SHOPIFY_SHOP_URL")
    shopify_api_token: str = Field(..., env="SHOPIFY_API_TOKEN")
    shopify_api_version: str = Field(default="2024-01", env="SHOPIFY_API_VERSION")

    # everstox Configuration
    everstox_api_url: str = Field(..., env="EVERSTOX_API_URL")
    everstox_shop_id: str = Field(..., env="EVERSTOX_SHOP_ID")

    # Application Configuration
    days_lookback: int = Field(default=14, env="DAYS_LOOKBACK")
    dry_run: bool = Field(default=True, env="DRY_RUN")
    log_level: str = Field(default="INFO", env="LOG_LEVEL")

    # Tag Configuration
    tag_blacklist: str = Field(default="", env="TAG_BLACKLIST")
    tag_whitelist: str = Field(default="", env="TAG_WHITELIST")

    # GraphQL Configuration
    max_page_size: int = 50
    max_retries: int = 3
    initial_backoff: float = 1.0
    max_backoff: float = 60.0

    # Idempotency
    processed_orders_file: str = ".processed_orders.json"

    @property
    def shopify_graphql_url(self) -> str:
        """Get Shopify GraphQL API URL."""
        return f"https://{self.shopify_shop_url}/admin/api/{self.shopify_api_version}/graphql.json"

    @property
    def blacklist_tags(self) -> set[str]:
        """Get blacklist tags as a set."""
        if not self.tag_blacklist:
            return set()
        return {tag.strip().lower() for tag in self.tag_blacklist.split(",")}

    @property
    def whitelist_tags(self) -> set[str]:
        """Get whitelist tags as a set."""
        if not self.tag_whitelist:
            return set()
        return {tag.strip().lower() for tag in self.tag_whitelist.split(",")}

    class Config:
        """Pydantic config."""

        env_file = ".env"
        case_sensitive = False


# Global settings instance
settings = Settings()
