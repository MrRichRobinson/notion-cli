"""
Output formatters for Notion CLI.

This module provides formatters for displaying Notion API objects in various formats:
- JSON: Pretty-printed JSON for structured output
- Table: ASCII table for terminal display
- Markdown: Export-friendly markdown format

All formatters implement the OutputFormatter protocol and can be accessed via the
formatter registry and factory function.
"""

from abc import ABC, abstractmethod
import json
from typing import Union, TypeVar, Protocol, runtime_checkable

from notion_cli.notion_api.types import (
    Page,
    Database,
    Block,
    User,
    Comment,
    extract_plain_text,
)


# Type alias for all formattable types
FormattableItem = Union[Page, Database, Block, User, Comment]
FormattableList = list[FormattableItem]
Formattable = Union[FormattableItem, FormattableList]

T = TypeVar("T", bound=FormattableItem)


@runtime_checkable
class OutputFormatter(Protocol):
    """Protocol for output formatters.

    All formatters must implement a format() method that takes a Notion object
    or list of objects and returns a formatted string.
    """

    def format(self, data: Formattable) -> str:
        """Format Notion data for output.

        Args:
            data: A single Notion object (Page, Database, Block, User, Comment)
                  or a list of such objects.

        Returns:
            Formatted string representation of the data.
        """
        ...


class BaseFormatter(ABC):
    """Abstract base class for formatters with common functionality."""

    @abstractmethod
    def format(self, data: Formattable) -> str:
        """Format Notion data for output.

        Args:
            data: A single Notion object or list of objects.

        Returns:
            Formatted string representation.
        """
        pass

    def _is_list(self, data: Formattable) -> bool:
        """Check if data is a list of items."""
        return isinstance(data, list)

    def _get_type_name(self, item: FormattableItem) -> str:
        """Get the type name of a Notion object."""
        return type(item).__name__.lower()

    def _extract_title(self, page: Page) -> str:
        """Extract title from a page's properties.

        Args:
            page: Page object with properties.

        Returns:
            Title string or "Untitled" if not found.
        """
        for prop_name, prop_value in page.properties.items():
            if prop_value.get("type") == "title":
                title_array = prop_value.get("title", [])
                return extract_plain_text(title_array) or "Untitled"
        return "Untitled"


class JSONFormatter(BaseFormatter):
    """Format Notion objects as pretty-printed JSON.

    Uses indent=2 for readable output. Outputs the raw API response
    data for maximum fidelity.
    """

    def format(self, data: Formattable) -> str:
        """Format data as pretty-printed JSON.

        Args:
            data: Notion object(s) to format.

        Returns:
            JSON string with indent=2.
        """
        if self._is_list(data):
            items = [item.raw for item in data]  # type: ignore[union-attr]
            return json.dumps(items, indent=2)
        else:
            return json.dumps(data.raw, indent=2)  # type: ignore[union-attr]


class TableFormatter(BaseFormatter):
    """Format Notion objects as ASCII tables.

    Creates aligned ASCII tables suitable for terminal display.
    Columns vary based on object type:
    - Pages: ID, Title, Type, Created, Last Edited
    - Databases: ID, Title, Data Sources
    - Blocks: ID, Type, Has Children
    - Users: ID, Name, Type
    - Comments: ID, Discussion ID, Created
    """

    def __init__(self, max_width: int = 36):
        """Initialize the table formatter.

        Args:
            max_width: Maximum width for text columns (default 36).
        """
        self.max_width = max_width

    def format(self, data: Formattable) -> str:
        """Format data as an ASCII table.

        Args:
            data: Notion object(s) to format.

        Returns:
            ASCII table string.
        """
        if not self._is_list(data):
            data = [data]  # type: ignore[list-item]

        if not data:
            return "No items to display."

        # Determine the type from the first item
        first_item = data[0]  # type: ignore[index]
        type_name = self._get_type_name(first_item)  # type: ignore[arg-type]

        # Get appropriate columns and row data
        if type_name == "page":
            return self._format_pages(data)  # type: ignore[arg-type]
        elif type_name == "database":
            return self._format_databases(data)  # type: ignore[arg-type]
        elif type_name == "block":
            return self._format_blocks(data)  # type: ignore[arg-type]
        elif type_name == "user":
            return self._format_users(data)  # type: ignore[arg-type]
        elif type_name == "comment":
            return self._format_comments(data)  # type: ignore[arg-type]
        else:
            return f"Unknown type: {type_name}"

    def _format_pages(self, pages: list[Page]) -> str:
        """Format pages as a table."""
        headers = ["ID", "Title", "Type", "Created", "Last Edited"]
        rows = []
        for page in pages:
            parent_type = page.parent.get("type", "unknown")
            rows.append([
                self._truncate(page.id),
                self._truncate(self._extract_title(page)),
                parent_type,
                self._format_timestamp(page.created_time),
                self._format_timestamp(page.last_edited_time),
            ])
        return self._build_table(headers, rows)

    def _format_databases(self, databases: list[Database]) -> str:
        """Format databases as a table."""
        headers = ["ID", "Title", "Data Sources"]
        rows = []
        for db in databases:
            rows.append([
                self._truncate(db.id),
                self._truncate(db.title or "Untitled"),
                str(len(db.data_sources)),
            ])
        return self._build_table(headers, rows)

    def _format_blocks(self, blocks: list[Block]) -> str:
        """Format blocks as a table."""
        headers = ["ID", "Type", "Has Children"]
        rows = []
        for block in blocks:
            rows.append([
                self._truncate(block.id),
                block.type,
                "Yes" if block.has_children else "No",
            ])
        return self._build_table(headers, rows)

    def _format_users(self, users: list[User]) -> str:
        """Format users as a table."""
        headers = ["ID", "Name", "Type"]
        rows = []
        for user in users:
            rows.append([
                self._truncate(user.id),
                self._truncate(user.name or "(no name)"),
                user.type,
            ])
        return self._build_table(headers, rows)

    def _format_comments(self, comments: list[Comment]) -> str:
        """Format comments as a table."""
        headers = ["ID", "Discussion ID", "Created"]
        rows = []
        for comment in comments:
            rows.append([
                self._truncate(comment.id),
                self._truncate(comment.discussion_id),
                self._format_timestamp(comment.created_time),
            ])
        return self._build_table(headers, rows)

    def _build_table(self, headers: list[str], rows: list[list[str]]) -> str:
        """Build an ASCII table from headers and rows.

        Args:
            headers: Column header names.
            rows: List of row data (each row is a list of strings).

        Returns:
            Formatted ASCII table string.
        """
        if not rows:
            return "No items to display."

        # Calculate column widths
        col_widths = [len(h) for h in headers]
        for row in rows:
            for i, cell in enumerate(row):
                col_widths[i] = max(col_widths[i], len(cell))

        # Build separator line
        separator = "+" + "+".join("-" * (w + 2) for w in col_widths) + "+"

        # Build header row
        header_row = "|" + "|".join(
            f" {h.ljust(col_widths[i])} " for i, h in enumerate(headers)
        ) + "|"

        # Build data rows
        data_rows = []
        for row in rows:
            data_row = "|" + "|".join(
                f" {cell.ljust(col_widths[i])} " for i, cell in enumerate(row)
            ) + "|"
            data_rows.append(data_row)

        # Assemble table
        lines = [separator, header_row, separator]
        lines.extend(data_rows)
        lines.append(separator)

        return "\n".join(lines)

    def _truncate(self, text: str, max_len: int | None = None) -> str:
        """Truncate text to max length with ellipsis.

        Args:
            text: Text to truncate.
            max_len: Maximum length (defaults to self.max_width).

        Returns:
            Truncated text with "..." if needed.
        """
        max_len = max_len or self.max_width
        if len(text) <= max_len:
            return text
        return text[:max_len - 3] + "..."

    def _format_timestamp(self, timestamp: str) -> str:
        """Format ISO timestamp to readable date.

        Args:
            timestamp: ISO 8601 timestamp string.

        Returns:
            Formatted date string (YYYY-MM-DD HH:MM).
        """
        if not timestamp:
            return ""
        # Extract date and time parts from ISO format
        # Format: 2024-01-15T10:30:00.000Z
        try:
            date_part = timestamp[:10]  # 2024-01-15
            time_part = timestamp[11:16]  # 10:30
            return f"{date_part} {time_part}"
        except (IndexError, TypeError):
            return timestamp


class MarkdownFormatter(BaseFormatter):
    """Format Notion objects as markdown.

    Creates export-friendly markdown suitable for documentation
    or further processing.
    """

    def format(self, data: Formattable) -> str:
        """Format data as markdown.

        Args:
            data: Notion object(s) to format.

        Returns:
            Markdown string.
        """
        if not self._is_list(data):
            data = [data]  # type: ignore[list-item]

        if not data:
            return "*No items to display.*"

        # Determine the type from the first item
        first_item = data[0]  # type: ignore[index]
        type_name = self._get_type_name(first_item)  # type: ignore[arg-type]

        # Format based on type
        if type_name == "page":
            return self._format_pages(data)  # type: ignore[arg-type]
        elif type_name == "database":
            return self._format_databases(data)  # type: ignore[arg-type]
        elif type_name == "block":
            return self._format_blocks(data)  # type: ignore[arg-type]
        elif type_name == "user":
            return self._format_users(data)  # type: ignore[arg-type]
        elif type_name == "comment":
            return self._format_comments(data)  # type: ignore[arg-type]
        else:
            return f"*Unknown type: {type_name}*"

    def _format_pages(self, pages: list[Page]) -> str:
        """Format pages as markdown."""
        lines = ["# Pages", ""]
        for page in pages:
            title = self._extract_title(page)
            parent_type = page.parent.get("type", "unknown")
            lines.extend([
                f"## {title}",
                "",
                f"- **ID:** `{page.id}`",
                f"- **Type:** {parent_type}",
                f"- **Created:** {page.created_time}",
                f"- **Last Edited:** {page.last_edited_time}",
                f"- **Archived:** {page.archived}",
                "",
            ])
        return "\n".join(lines)

    def _format_databases(self, databases: list[Database]) -> str:
        """Format databases as markdown."""
        lines = ["# Databases", ""]
        for db in databases:
            lines.extend([
                f"## {db.title or 'Untitled'}",
                "",
                f"- **ID:** `{db.id}`",
                f"- **Data Sources:** {len(db.data_sources)}",
                f"- **Archived:** {db.archived}",
                "",
            ])
            if db.data_sources:
                lines.append("### Data Sources")
                lines.append("")
                for ds in db.data_sources:
                    lines.append(f"- `{ds.id}` ({ds.type})")
                lines.append("")
        return "\n".join(lines)

    def _format_blocks(self, blocks: list[Block]) -> str:
        """Format blocks as markdown."""
        lines = ["# Blocks", ""]
        for block in blocks:
            text_content = block.plain_text()
            lines.extend([
                f"## Block: {block.type}",
                "",
                f"- **ID:** `{block.id}`",
                f"- **Type:** {block.type}",
                f"- **Has Children:** {block.has_children}",
            ])
            if text_content:
                lines.extend([
                    f"- **Content:** {text_content}",
                ])
            lines.append("")
        return "\n".join(lines)

    def _format_users(self, users: list[User]) -> str:
        """Format users as markdown."""
        lines = ["# Users", ""]
        for user in users:
            lines.extend([
                f"## {user.name or '(unnamed)'}",
                "",
                f"- **ID:** `{user.id}`",
                f"- **Type:** {user.type}",
            ])
            if user.avatar_url:
                lines.append(f"- **Avatar:** {user.avatar_url}")
            lines.append("")
        return "\n".join(lines)

    def _format_comments(self, comments: list[Comment]) -> str:
        """Format comments as markdown."""
        lines = ["# Comments", ""]
        for comment in comments:
            text = comment.plain_text()
            lines.extend([
                f"## Comment",
                "",
                f"- **ID:** `{comment.id}`",
                f"- **Discussion ID:** `{comment.discussion_id}`",
                f"- **Created:** {comment.created_time}",
            ])
            if text:
                lines.extend([
                    "",
                    f"> {text}",
                ])
            lines.append("")
        return "\n".join(lines)


# Formatter Registry
_FORMATTER_REGISTRY: dict[str, type[BaseFormatter]] = {
    "json": JSONFormatter,
    "table": TableFormatter,
    "markdown": MarkdownFormatter,
}


def register_formatter(name: str, formatter_class: type[BaseFormatter]) -> None:
    """Register a custom formatter.

    Args:
        name: Name to register the formatter under (e.g., "csv").
        formatter_class: Formatter class (must extend BaseFormatter).
    """
    _FORMATTER_REGISTRY[name.lower()] = formatter_class


def get_formatter(format_name: str) -> BaseFormatter:
    """Factory function to get a formatter by name.

    Args:
        format_name: Name of the formatter ("json", "table", "markdown").

    Returns:
        Instance of the requested formatter.

    Raises:
        ValueError: If the format name is not registered.
    """
    format_name = format_name.lower()
    if format_name not in _FORMATTER_REGISTRY:
        available = ", ".join(sorted(_FORMATTER_REGISTRY.keys()))
        raise ValueError(
            f"Unknown format: '{format_name}'. Available formats: {available}"
        )
    return _FORMATTER_REGISTRY[format_name]()


def list_formatters() -> list[str]:
    """List all available formatter names.

    Returns:
        List of registered formatter names.
    """
    return sorted(_FORMATTER_REGISTRY.keys())
