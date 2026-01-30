"""Unit tests for TagHandler."""
import pytest

from shopify_connector.utils.tag_handler import TagHandler


@pytest.mark.unit
class TestTagHandler:
    """Test TagHandler functionality."""

    def test_priority_parsing_colon_format(self):
        """Test parsing priority:50 format."""
        handler = TagHandler()
        tags = ["priority:50", "express"]
        priority = handler.parse_priority(tags)
        assert priority == 50

    def test_priority_parsing_dash_format(self):
        """Test parsing priority-50 format."""
        handler = TagHandler()
        tags = ["priority-75", "domestic"]
        priority = handler.parse_priority(tags)
        assert priority == 75

    def test_priority_parsing_underscore_format(self):
        """Test parsing priority_50 format."""
        handler = TagHandler()
        tags = ["priority_30"]
        priority = handler.parse_priority(tags)
        assert priority == 30

    def test_priority_parsing_space_format(self):
        """Test parsing 'priority 50' format."""
        handler = TagHandler()
        tags = ["priority 25"]
        priority = handler.parse_priority(tags)
        assert priority == 25

    def test_priority_parsing_p_format(self):
        """Test parsing p:50 and p50 formats."""
        handler = TagHandler()

        tags1 = ["p:80"]
        assert handler.parse_priority(tags1) == 80

        tags2 = ["p90"]
        assert handler.parse_priority(tags2) == 90

    def test_priority_parsing_case_insensitive(self):
        """Test that priority parsing is case-insensitive."""
        handler = TagHandler()

        tags = ["PRIORITY:50", "Priority-60", "pRiOrItY_70"]
        # Should return highest priority
        priority = handler.parse_priority(tags)
        assert priority == 70

    def test_priority_parsing_multiple_priorities(self):
        """Test that highest priority is selected when multiple exist."""
        handler = TagHandler()
        tags = ["priority:30", "p:50", "priority-20"]
        priority = handler.parse_priority(tags)
        assert priority == 50

    def test_priority_parsing_out_of_range(self):
        """Test that out-of-range priorities are ignored."""
        handler = TagHandler()

        # Priority > 99
        tags1 = ["priority:150"]
        assert handler.parse_priority(tags1) is None

        # Priority < 1
        tags2 = ["priority:0"]
        assert handler.parse_priority(tags2) is None

        # Negative priority
        tags3 = ["priority:-5"]
        assert handler.parse_priority(tags3) is None

    def test_priority_parsing_no_priority(self):
        """Test that None is returned when no priority tags exist."""
        handler = TagHandler()
        tags = ["express", "domestic", "standard"]
        priority = handler.parse_priority(tags)
        assert priority is None

    def test_priority_parsing_invalid_format(self):
        """Test that invalid formats are ignored."""
        handler = TagHandler()
        tags = ["priority:abc", "priority", "50"]
        priority = handler.parse_priority(tags)
        assert priority is None

    def test_should_process_no_filters(self, monkeypatch):
        """Test that all orders pass when no filters are set."""
        from shopify_connector import config

        # Mock the underlying string attributes, not the @property methods
        monkeypatch.setattr(config.settings, "tag_blacklist", "")
        monkeypatch.setattr(config.settings, "tag_whitelist", "")

        handler = TagHandler()
        tags = ["any", "tags", "here"]
        should_process, reason = handler.should_process_order(tags)
        assert should_process is True

    def test_should_process_blacklist_only(self, monkeypatch):
        """Test blacklist filtering."""
        from shopify_connector import config

        # Mock the underlying string attributes
        monkeypatch.setattr(config.settings, "tag_blacklist", "test,fraud")
        monkeypatch.setattr(config.settings, "tag_whitelist", "")

        handler = TagHandler()

        # Order without blacklisted tags should pass
        tags1 = ["express", "domestic"]
        should_process, _ = handler.should_process_order(tags1)
        assert should_process is True

        # Order with blacklisted tag should fail
        tags2 = ["express", "test"]
        should_process, reason = handler.should_process_order(tags2)
        assert should_process is False
        assert "blacklisted" in reason.lower()

    def test_should_process_whitelist_only(self, monkeypatch):
        """Test whitelist filtering."""
        from shopify_connector import config

        # Mock the underlying string attributes
        monkeypatch.setattr(config.settings, "tag_blacklist", "")
        monkeypatch.setattr(config.settings, "tag_whitelist", "vip,priority")

        handler = TagHandler()

        # Order with whitelisted tag should pass
        tags1 = ["vip", "domestic"]
        should_process, _ = handler.should_process_order(tags1)
        assert should_process is True

        # Order without whitelisted tag should fail
        tags2 = ["standard", "domestic"]
        should_process, reason = handler.should_process_order(tags2)
        assert should_process is False
        assert "whitelisted" in reason.lower()

    def test_should_process_whitelist_and_blacklist(self, monkeypatch):
        """Test whitelist takes precedence, then blacklist is applied."""
        from shopify_connector import config

        # Mock the underlying string attributes
        monkeypatch.setattr(config.settings, "tag_blacklist", "cancelled")
        monkeypatch.setattr(config.settings, "tag_whitelist", "vip,priority")

        handler = TagHandler()

        # Order with whitelisted tag and no blacklisted tags → pass
        tags1 = ["vip"]
        should_process, _ = handler.should_process_order(tags1)
        assert should_process is True

        # Order with whitelisted tag BUT also blacklisted tag → fail
        tags2 = ["vip", "cancelled"]
        should_process, reason = handler.should_process_order(tags2)
        assert should_process is False
        assert "blacklisted" in reason.lower()

        # Order without whitelisted tag → fail (doesn't matter if blacklisted or not)
        tags3 = ["standard"]
        should_process, reason = handler.should_process_order(tags3)
        assert should_process is False
        assert "whitelisted" in reason.lower()

    def test_tag_matching_case_insensitive(self, monkeypatch):
        """Test that tag matching is case-insensitive."""
        from shopify_connector import config

        # Mock the underlying string attributes
        monkeypatch.setattr(config.settings, "tag_blacklist", "test,fraud")
        monkeypatch.setattr(config.settings, "tag_whitelist", "")

        handler = TagHandler()

        # Uppercase tags should still match lowercase blacklist
        tags = ["EXPRESS", "TEST", "DOMESTIC"]
        should_process, _ = handler.should_process_order(tags)
        assert should_process is False
