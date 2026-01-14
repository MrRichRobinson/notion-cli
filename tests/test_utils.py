"""
Tests for notion_cli.notion_api.utils module.
"""

import pytest

from notion_cli.notion_api.utils import normalize_id, extract_id_from_url


class TestNormalizeId:
    """Tests for the normalize_id function."""

    def test_bare_uuid(self):
        """Test normalization of bare (unhyphenated) UUID."""
        bare_id = "abc123def456abc123def456abc12345"
        assert normalize_id(bare_id) == "abc123def456abc123def456abc12345"

    def test_bare_uuid_uppercase(self):
        """Test normalization of uppercase bare UUID."""
        bare_id = "ABC123DEF456ABC123DEF456ABC12345"
        assert normalize_id(bare_id) == "abc123def456abc123def456abc12345"

    def test_bare_uuid_mixed_case(self):
        """Test normalization of mixed case bare UUID."""
        bare_id = "AbC123dEf456AbC123dEf456AbC12345"
        assert normalize_id(bare_id) == "abc123def456abc123def456abc12345"

    def test_hyphenated_uuid(self):
        """Test normalization of hyphenated UUID."""
        hyphenated_id = "abc12345-def4-5678-9abc-def456abc123"
        assert normalize_id(hyphenated_id) == "abc12345def456789abcdef456abc123"

    def test_hyphenated_uuid_uppercase(self):
        """Test normalization of uppercase hyphenated UUID."""
        hyphenated_id = "ABC12345-DEF4-5678-9ABC-DEF456ABC123"
        assert normalize_id(hyphenated_id) == "abc12345def456789abcdef456abc123"

    def test_notion_url_with_title(self):
        """Test extraction from Notion URL with page title."""
        url = "https://notion.so/workspace/My-Page-abc123def456abc123def456abc12345"
        assert normalize_id(url) == "abc123def456abc123def456abc12345"

    def test_notion_url_bare(self):
        """Test extraction from Notion URL with bare ID."""
        url = "https://notion.so/abc123def456abc123def456abc12345"
        assert normalize_id(url) == "abc123def456abc123def456abc12345"

    def test_notion_url_with_hyphenated_id(self):
        """Test extraction from Notion URL with hyphenated ID."""
        url = "https://notion.so/workspace/Page-abc12345-def4-5678-9abc-def456abc123"
        assert normalize_id(url) == "abc12345def456789abcdef456abc123"

    def test_notion_site_url(self):
        """Test extraction from notion.site URL."""
        url = "https://my-workspace.notion.site/Page-abc123def456abc123def456abc12345"
        assert normalize_id(url) == "abc123def456abc123def456abc12345"

    def test_with_whitespace(self):
        """Test that whitespace is stripped."""
        assert normalize_id("  abc123def456abc123def456abc12345  ") == "abc123def456abc123def456abc12345"

    def test_invalid_id_raises_error(self):
        """Test that invalid IDs raise ValueError."""
        with pytest.raises(ValueError) as exc_info:
            normalize_id("not-a-valid-id")
        assert "Invalid Notion ID" in str(exc_info.value)

    def test_empty_string_raises_error(self):
        """Test that empty string raises ValueError."""
        with pytest.raises(ValueError):
            normalize_id("")

    def test_short_hex_raises_error(self):
        """Test that hex string shorter than 32 chars raises ValueError."""
        with pytest.raises(ValueError):
            normalize_id("abc123")


class TestExtractIdFromUrl:
    """Tests for the extract_id_from_url function."""

    def test_id_at_end_of_path(self):
        """Test extraction when ID is at end of path."""
        url = "https://notion.so/My-Page-Title-abc123def456abc123def456abc12345"
        assert extract_id_from_url(url) == "abc123def456abc123def456abc12345"

    def test_id_with_query_params(self):
        """Test extraction when URL has query parameters."""
        url = "https://notion.so/Page-abc123def456abc123def456abc12345?v=xyz"
        assert extract_id_from_url(url) == "abc123def456abc123def456abc12345"

    def test_hyphenated_id_in_url(self):
        """Test extraction of hyphenated ID from URL."""
        url = "https://notion.so/abc12345-def4-5678-9abc-def456abc123"
        assert extract_id_from_url(url) == "abc12345def456789abcdef456abc123"

    def test_multiple_ids_returns_last(self):
        """Test that when multiple IDs exist, last one is returned."""
        # This handles database pages where both database and page ID might appear
        url = "https://notion.so/db12abc456def789012345678901234a/ab98abc654def321012345678901234b"
        assert extract_id_from_url(url) == "ab98abc654def321012345678901234b"

    def test_url_without_id_raises_error(self):
        """Test that URL without ID raises ValueError."""
        with pytest.raises(ValueError) as exc_info:
            extract_id_from_url("https://notion.so/some-page")
        assert "Could not extract" in str(exc_info.value)

    def test_private_url_format(self):
        """Test extraction from private page URL format."""
        url = "https://www.notion.so/myworkspace/Test-Page-abc123def456abc123def456abc12345?pvs=4"
        assert extract_id_from_url(url) == "abc123def456abc123def456abc12345"
