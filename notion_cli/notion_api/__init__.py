"""
Notion API client library.

This module provides a Python interface to the Notion API (version 2025-09-03).
"""

from notion_cli.notion_api.config import get_api_key, get_config, API_VERSION
from notion_cli.notion_api.errors import (
    NotionError,
    AuthenticationError,
    RateLimitError,
    NotFoundError,
    ValidationError,
)
from notion_cli.notion_api.types import (
    Page,
    Database,
    DataSource,
    Block,
    User,
    Comment,
    extract_plain_text,
    extract_title,
)
from notion_cli.notion_api.formatters import (
    OutputFormatter,
    JSONFormatter,
    TableFormatter,
    MarkdownFormatter,
    get_formatter,
    register_formatter,
    list_formatters,
)

__all__ = [
    # Config
    "get_api_key",
    "get_config",
    "API_VERSION",
    # Errors
    "NotionError",
    "AuthenticationError",
    "RateLimitError",
    "NotFoundError",
    "ValidationError",
    # Types
    "Page",
    "Database",
    "DataSource",
    "Block",
    "User",
    "Comment",
    "extract_plain_text",
    "extract_title",
    # Formatters
    "OutputFormatter",
    "JSONFormatter",
    "TableFormatter",
    "MarkdownFormatter",
    "get_formatter",
    "register_formatter",
    "list_formatters",
]

__version__ = "0.1.0"
