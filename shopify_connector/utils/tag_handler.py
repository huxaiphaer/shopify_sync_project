"""Tag handling utilities for order filtering and priority parsing."""
import logging
import re
from typing import Optional

from shopify_connector.config import settings

logger = logging.getLogger(__name__)


class TagHandler:
    """Handles tag-based filtering and priority parsing."""

    def __init__(self):
        """Initialize tag handler."""
        self.blacklist = settings.blacklist_tags
        self.whitelist = settings.whitelist_tags

    def should_process_order(self, tags: list[str]) -> tuple[bool, str]:
        """
        Determine if an order should be processed based on tags.

        Blacklist/Whitelist logic:
        1. If whitelist is defined and non-empty:
           - Order MUST have at least one whitelisted tag to be processed
           - Blacklist is then checked as a secondary filter
        2. If only blacklist is defined:
           - Order must NOT have any blacklisted tags
        3. If neither is defined, all orders are processed

        Args:
            tags: List of order tags

        Returns:
            Tuple of (should_process, reason)
        """
        # Normalize tags to lowercase for comparison
        normalized_tags = {tag.strip().lower() for tag in tags}

        # If whitelist is defined, order must have at least one whitelisted tag
        if self.whitelist:
            has_whitelisted_tag = bool(normalized_tags & self.whitelist)
            if not has_whitelisted_tag:
                return False, f"No whitelisted tags found. Required: {self.whitelist}"

        # Check blacklist (applies regardless of whitelist)
        blacklisted_tags = normalized_tags & self.blacklist
        if blacklisted_tags:
            return False, f"Contains blacklisted tags: {blacklisted_tags}"

        return True, "Passed tag filters"

    def parse_priority(self, tags: list[str]) -> Optional[int]:
        """
        Parse order priority from tags.

        Looks for tags in formats:
        - priority:50
        - priority-50
        - priority_50
        - priority 50
        - p:50
        - p50

        Priority must be between 1-99. If multiple priority tags exist,
        the highest valid priority is used.

        Args:
            tags: List of order tags

        Returns:
            Priority value (1-99) or None if no valid priority found
        """
        priorities = []

        # Regex patterns for different priority formats
        # Use negative lookbehind (?<!-) to avoid matching negative numbers
        patterns = [
            r"priority[:_\s]+(?<!-)(\d+)",  # priority:50, priority_50, priority 50
            r"priority-(?<!--)(\d+)",  # priority-50 (but not priority--50)
            r"p[:_](?<!-)(\d+)",  # p:50, p_50
            r"p-(?<!--)(\d+)",  # p-50 (but not p--50)
            r"\bp(?<!-)(\d+)\b",  # p50 (with word boundaries)
        ]

        for tag in tags:
            tag_lower = tag.strip().lower()
            for pattern in patterns:
                match = re.search(pattern, tag_lower)
                if match:
                    try:
                        priority = int(match.group(1))
                        if 1 <= priority <= 99:
                            priorities.append(priority)
                            logger.debug(f"Found valid priority {priority} in tag '{tag}'")
                        else:
                            logger.warning(
                                f"Priority {priority} in tag '{tag}' out of range (1-99), ignoring"
                            )
                    except (ValueError, IndexError):
                        logger.warning(f"Could not parse priority from tag '{tag}'")
                        continue

        if priorities:
            # Use the highest priority found
            max_priority = max(priorities)
            logger.info(f"Selected priority: {max_priority} from tags: {tags}")
            return max_priority

        logger.debug(f"No valid priority found in tags: {tags}")
        return None
