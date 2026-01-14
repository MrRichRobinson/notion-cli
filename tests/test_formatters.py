"""
Tests for output formatters module.
"""

import json
import pytest

from notion_cli.notion_api.formatters import (
    OutputFormatter,
    BaseFormatter,
    JSONFormatter,
    TableFormatter,
    MarkdownFormatter,
    get_formatter,
    register_formatter,
    list_formatters,
)
from notion_cli.notion_api.types import (
    Page,
    Database,
    Block,
    User,
    Comment,
)


class TestJSONFormatter:
    """Tests for JSONFormatter."""

    def test_format_single_page(self, sample_page_response):
        """Format a single page as JSON."""
        page = Page.from_api(sample_page_response)
        formatter = JSONFormatter()

        result = formatter.format(page)

        # Verify valid JSON
        parsed = json.loads(result)
        assert parsed["id"] == page.id
        assert parsed["object"] == "page"

    def test_format_page_list(self, sample_page_response):
        """Format a list of pages as JSON."""
        page = Page.from_api(sample_page_response)
        formatter = JSONFormatter()

        result = formatter.format([page, page])

        # Verify valid JSON array
        parsed = json.loads(result)
        assert isinstance(parsed, list)
        assert len(parsed) == 2
        assert all(p["id"] == page.id for p in parsed)

    def test_format_database(self, sample_database_response):
        """Format a database as JSON."""
        database = Database.from_api(sample_database_response)
        formatter = JSONFormatter()

        result = formatter.format(database)

        parsed = json.loads(result)
        assert parsed["id"] == database.id
        assert parsed["object"] == "database"

    def test_format_block(self, sample_block_response):
        """Format a block as JSON."""
        block = Block.from_api(sample_block_response)
        formatter = JSONFormatter()

        result = formatter.format(block)

        parsed = json.loads(result)
        assert parsed["id"] == block.id
        assert parsed["type"] == "paragraph"

    def test_format_user(self, sample_user_response):
        """Format a user as JSON."""
        user = User.from_api(sample_user_response)
        formatter = JSONFormatter()

        result = formatter.format(user)

        parsed = json.loads(result)
        assert parsed["id"] == user.id
        assert parsed["type"] == "person"

    def test_format_comment(self, sample_comment_response):
        """Format a comment as JSON."""
        comment = Comment.from_api(sample_comment_response)
        formatter = JSONFormatter()

        result = formatter.format(comment)

        parsed = json.loads(result)
        assert parsed["id"] == comment.id
        assert parsed["discussion_id"] == comment.discussion_id

    def test_json_has_indent(self, sample_page_response):
        """JSON output uses indent=2."""
        page = Page.from_api(sample_page_response)
        formatter = JSONFormatter()

        result = formatter.format(page)

        # Check for indentation (multiple lines with leading spaces)
        lines = result.split("\n")
        assert len(lines) > 1
        # Check that some lines have indentation
        indented_lines = [line for line in lines if line.startswith("  ")]
        assert len(indented_lines) > 0


class TestTableFormatter:
    """Tests for TableFormatter."""

    def test_format_page_table(self, sample_page_response):
        """Format a page as a table with aligned columns."""
        page = Page.from_api(sample_page_response)
        formatter = TableFormatter()

        result = formatter.format(page)

        # Verify table structure
        assert "+" in result  # Has separators
        assert "|" in result  # Has column dividers
        assert "ID" in result  # Has headers
        assert "Title" in result
        assert "Created" in result
        assert page.id[:10] in result  # Contains truncated ID

    def test_format_page_list_table(self, sample_page_response):
        """Format multiple pages as a table."""
        page = Page.from_api(sample_page_response)
        formatter = TableFormatter()

        result = formatter.format([page, page])

        # Count data rows (excluding header and separators)
        lines = result.split("\n")
        data_lines = [line for line in lines if line.startswith("|") and "ID" not in line]
        assert len(data_lines) == 2

    def test_format_database_table(self, sample_database_response):
        """Format a database as a table."""
        database = Database.from_api(sample_database_response)
        formatter = TableFormatter()

        result = formatter.format(database)

        assert "ID" in result
        assert "Title" in result
        assert "Data Sources" in result
        assert "1" in result  # Data sources count

    def test_format_block_table(self, sample_block_response):
        """Format a block as a table."""
        block = Block.from_api(sample_block_response)
        formatter = TableFormatter()

        result = formatter.format(block)

        assert "ID" in result
        assert "Type" in result
        assert "Has Children" in result
        assert "paragraph" in result
        assert "No" in result  # has_children is False

    def test_format_user_table(self, sample_user_response):
        """Format a user as a table."""
        user = User.from_api(sample_user_response)
        formatter = TableFormatter()

        result = formatter.format(user)

        assert "ID" in result
        assert "Name" in result
        assert "Type" in result
        assert "Test User" in result
        assert "person" in result

    def test_format_comment_table(self, sample_comment_response):
        """Format a comment as a table."""
        comment = Comment.from_api(sample_comment_response)
        formatter = TableFormatter()

        result = formatter.format(comment)

        assert "ID" in result
        assert "Discussion ID" in result
        assert "Created" in result

    def test_table_columns_aligned(self, sample_page_response):
        """Table columns are properly aligned."""
        page = Page.from_api(sample_page_response)
        formatter = TableFormatter()

        result = formatter.format(page)

        lines = result.split("\n")
        # All lines should have the same length (aligned columns)
        line_lengths = set(len(line) for line in lines if line)
        assert len(line_lengths) == 1

    def test_empty_list_message(self):
        """Empty list shows appropriate message."""
        formatter = TableFormatter()

        result = formatter.format([])

        assert "No items to display" in result

    def test_truncation(self, sample_page_response):
        """Long values are truncated."""
        formatter = TableFormatter(max_width=10)

        result = formatter._truncate("This is a very long string", 10)

        assert len(result) == 10
        assert result.endswith("...")


class TestMarkdownFormatter:
    """Tests for MarkdownFormatter."""

    def test_format_page_markdown(self, sample_page_response):
        """Format a page as markdown."""
        page = Page.from_api(sample_page_response)
        formatter = MarkdownFormatter()

        result = formatter.format(page)

        # Verify markdown structure
        assert "# Pages" in result
        assert "## Test Page" in result
        assert f"- **ID:** `{page.id}`" in result
        assert "- **Created:**" in result
        assert "- **Archived:**" in result

    def test_format_database_markdown(self, sample_database_response):
        """Format a database as markdown."""
        database = Database.from_api(sample_database_response)
        formatter = MarkdownFormatter()

        result = formatter.format(database)

        assert "# Databases" in result
        assert "## Test Database" in result
        assert f"- **ID:** `{database.id}`" in result
        assert "- **Data Sources:** 1" in result
        assert "### Data Sources" in result

    def test_format_block_markdown(self, sample_block_response):
        """Format a block as markdown."""
        block = Block.from_api(sample_block_response)
        formatter = MarkdownFormatter()

        result = formatter.format(block)

        assert "# Blocks" in result
        assert "## Block: paragraph" in result
        assert f"- **ID:** `{block.id}`" in result
        assert "- **Has Children:** False" in result
        assert "- **Content:** Hello, world!" in result

    def test_format_user_markdown(self, sample_user_response):
        """Format a user as markdown."""
        user = User.from_api(sample_user_response)
        formatter = MarkdownFormatter()

        result = formatter.format(user)

        assert "# Users" in result
        assert "## Test User" in result
        assert f"- **ID:** `{user.id}`" in result
        assert "- **Type:** person" in result
        assert "- **Avatar:**" in result

    def test_format_comment_markdown(self, sample_comment_response):
        """Format a comment as markdown."""
        comment = Comment.from_api(sample_comment_response)
        formatter = MarkdownFormatter()

        result = formatter.format(comment)

        assert "# Comments" in result
        assert "## Comment" in result
        assert f"- **ID:** `{comment.id}`" in result
        assert f"- **Discussion ID:** `{comment.discussion_id}`" in result
        assert "> This is a test comment" in result

    def test_markdown_list(self, sample_page_response):
        """Format list of items as markdown."""
        page = Page.from_api(sample_page_response)
        formatter = MarkdownFormatter()

        result = formatter.format([page, page])

        # Should have multiple sections
        assert result.count("## Test Page") == 2

    def test_valid_markdown_headers(self, sample_page_response):
        """Markdown uses valid header syntax."""
        page = Page.from_api(sample_page_response)
        formatter = MarkdownFormatter()

        result = formatter.format(page)

        # Check markdown headers start at beginning of line
        lines = result.split("\n")
        header_lines = [line for line in lines if line.startswith("#")]
        assert len(header_lines) >= 2  # At least # and ##


class TestFormatterFactory:
    """Tests for formatter factory function."""

    def test_get_json_formatter(self):
        """Factory returns JSONFormatter for 'json'."""
        formatter = get_formatter("json")

        assert isinstance(formatter, JSONFormatter)

    def test_get_table_formatter(self):
        """Factory returns TableFormatter for 'table'."""
        formatter = get_formatter("table")

        assert isinstance(formatter, TableFormatter)

    def test_get_markdown_formatter(self):
        """Factory returns MarkdownFormatter for 'markdown'."""
        formatter = get_formatter("markdown")

        assert isinstance(formatter, MarkdownFormatter)

    def test_case_insensitive(self):
        """Factory is case insensitive."""
        assert isinstance(get_formatter("JSON"), JSONFormatter)
        assert isinstance(get_formatter("Table"), TableFormatter)
        assert isinstance(get_formatter("MARKDOWN"), MarkdownFormatter)

    def test_unknown_format_raises_error(self):
        """Factory raises ValueError for unknown format."""
        with pytest.raises(ValueError) as exc_info:
            get_formatter("unknown")

        assert "Unknown format" in str(exc_info.value)
        assert "unknown" in str(exc_info.value)
        assert "json" in str(exc_info.value)  # Shows available formats

    def test_list_formatters(self):
        """list_formatters returns all available formatters."""
        formatters = list_formatters()

        assert "json" in formatters
        assert "table" in formatters
        assert "markdown" in formatters
        assert formatters == sorted(formatters)  # Alphabetically sorted


class TestFormatterRegistry:
    """Tests for formatter registration."""

    def test_register_custom_formatter(self):
        """Can register a custom formatter."""

        class CustomFormatter(BaseFormatter):
            def format(self, data):
                return "custom"

        register_formatter("custom", CustomFormatter)

        formatter = get_formatter("custom")
        assert isinstance(formatter, CustomFormatter)
        assert formatter.format(None) == "custom"

        # Cleanup
        from notion_cli.notion_api.formatters import _FORMATTER_REGISTRY
        del _FORMATTER_REGISTRY["custom"]

    def test_register_overwrites_existing(self):
        """Registering with existing name overwrites."""

        class NewJSONFormatter(BaseFormatter):
            def format(self, data):
                return "new json"

        original = get_formatter("json")
        register_formatter("json", NewJSONFormatter)

        new = get_formatter("json")
        assert isinstance(new, NewJSONFormatter)

        # Restore original
        register_formatter("json", JSONFormatter)


class TestOutputFormatterProtocol:
    """Tests for OutputFormatter protocol."""

    def test_json_formatter_implements_protocol(self):
        """JSONFormatter implements OutputFormatter protocol."""
        formatter = JSONFormatter()
        assert isinstance(formatter, OutputFormatter)

    def test_table_formatter_implements_protocol(self):
        """TableFormatter implements OutputFormatter protocol."""
        formatter = TableFormatter()
        assert isinstance(formatter, OutputFormatter)

    def test_markdown_formatter_implements_protocol(self):
        """MarkdownFormatter implements OutputFormatter protocol."""
        formatter = MarkdownFormatter()
        assert isinstance(formatter, OutputFormatter)
