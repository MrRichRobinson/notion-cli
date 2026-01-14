"""
Notion API type definitions.

This module provides dataclass types for Notion API objects.
All types preserve the original API payload in a `raw` field for future-proofing
against API changes and to allow access to any field not explicitly modeled.
"""

from dataclasses import dataclass
from typing import Optional


def extract_plain_text(rich_text: list[dict]) -> str:
    """Extract plain text from Notion rich_text array.

    Args:
        rich_text: List of rich text objects from Notion API.

    Returns:
        Concatenated plain text from all rich text items.
    """
    return "".join(item.get("plain_text", "") for item in rich_text)


def extract_title(title_array: list[dict]) -> str:
    """Extract title string from Notion title property.

    Args:
        title_array: Title property array from Notion API.

    Returns:
        Plain text title string.
    """
    return extract_plain_text(title_array)


@dataclass
class Page:
    """Represents a Notion page.

    Attributes:
        id: Unique identifier for the page.
        parent: Parent object containing type and parent ID.
        properties: Page properties dictionary.
        archived: Whether the page is archived.
        created_time: ISO 8601 timestamp of creation.
        last_edited_time: ISO 8601 timestamp of last edit.
        raw: Original API response for future-proofing.
    """
    id: str
    parent: dict
    properties: dict
    archived: bool
    created_time: str
    last_edited_time: str
    raw: dict

    @classmethod
    def from_api(cls, data: dict) -> "Page":
        """Create a Page from Notion API response.

        Args:
            data: Raw API response dictionary.

        Returns:
            Page instance with extracted fields.
        """
        return cls(
            id=data["id"],
            parent=data.get("parent", {}),
            properties=data.get("properties", {}),
            archived=data.get("archived", False),
            created_time=data.get("created_time", ""),
            last_edited_time=data.get("last_edited_time", ""),
            raw=data,
        )

    def to_dict(self) -> dict:
        """Return the original API response.

        Returns:
            The raw dictionary from the API.
        """
        return self.raw


@dataclass
class DataSource:
    """Represents a Notion database data source (2025 API model).

    In the 2025 API model, databases have data sources for querying.
    This replaces the previous properties-at-database-level model.

    Attributes:
        id: Unique identifier for the data source.
        type: Data source type (e.g., "default").
        properties: Schema definition for the data source.
        raw: Original API response for future-proofing.
    """
    id: str
    type: str
    properties: dict
    raw: dict

    @classmethod
    def from_api(cls, data: dict) -> "DataSource":
        """Create a DataSource from Notion API response.

        Args:
            data: Raw API response dictionary for a data source.

        Returns:
            DataSource instance with extracted fields.
        """
        return cls(
            id=data["id"],
            type=data.get("type", "default"),
            properties=data.get("properties", {}),
            raw=data,
        )


@dataclass
class Database:
    """Represents a Notion database.

    Attributes:
        id: Unique identifier for the database.
        title: Database title extracted from rich text.
        parent: Parent object containing type and parent ID.
        data_sources: List of DataSource objects (2025 API model).
        archived: Whether the database is archived.
        raw: Original API response for future-proofing.
    """
    id: str
    title: str
    parent: dict
    data_sources: list[DataSource]
    archived: bool
    raw: dict

    @classmethod
    def from_api(cls, data: dict) -> "Database":
        """Create a Database from Notion API response.

        Args:
            data: Raw API response dictionary.

        Returns:
            Database instance with extracted fields.
        """
        # Extract title from rich text array
        title_array = data.get("title", [])
        title = extract_title(title_array)

        # Parse data sources (2025 API model)
        data_sources_raw = data.get("data_sources", [])
        data_sources = [DataSource.from_api(ds) for ds in data_sources_raw]

        return cls(
            id=data["id"],
            title=title,
            parent=data.get("parent", {}),
            data_sources=data_sources,
            archived=data.get("archived", False),
            raw=data,
        )


@dataclass
class Block:
    """Represents a Notion block.

    Attributes:
        id: Unique identifier for the block.
        type: Block type (e.g., "paragraph", "heading_1", "bulleted_list_item").
        parent: Parent object containing type and parent ID.
        has_children: Whether this block has child blocks.
        archived: Whether the block is archived.
        in_trash: Whether the block is in trash.
        raw: Original API response for future-proofing.
    """
    id: str
    type: str
    parent: dict
    has_children: bool
    archived: bool
    in_trash: bool
    raw: dict

    @classmethod
    def from_api(cls, data: dict) -> "Block":
        """Create a Block from Notion API response.

        Args:
            data: Raw API response dictionary.

        Returns:
            Block instance with extracted fields.
        """
        return cls(
            id=data["id"],
            type=data.get("type", ""),
            parent=data.get("parent", {}),
            has_children=data.get("has_children", False),
            archived=data.get("archived", False),
            in_trash=data.get("in_trash", False),
            raw=data,
        )

    def plain_text(self) -> str:
        """Extract plain text from common block types.

        Supports: paragraph, heading_1, heading_2, heading_3,
        bulleted_list_item, numbered_list_item, to_do, toggle, quote,
        callout, and code blocks.

        Returns:
            Plain text content of the block, or empty string if not applicable.
        """
        # Block types that have rich_text content
        text_block_types = [
            "paragraph",
            "heading_1",
            "heading_2",
            "heading_3",
            "bulleted_list_item",
            "numbered_list_item",
            "to_do",
            "toggle",
            "quote",
            "callout",
            "code",
        ]

        if self.type not in text_block_types:
            return ""

        block_content = self.raw.get(self.type, {})
        rich_text = block_content.get("rich_text", [])
        return extract_plain_text(rich_text)


@dataclass
class User:
    """Represents a Notion user.

    Attributes:
        id: Unique identifier for the user.
        name: Display name of the user (may be None for some bot users).
        avatar_url: URL to the user's avatar image (may be None).
        type: User type ("person" or "bot").
        raw: Original API response for future-proofing.
    """
    id: str
    name: Optional[str]
    avatar_url: Optional[str]
    type: str
    raw: dict

    @classmethod
    def from_api(cls, data: dict) -> "User":
        """Create a User from Notion API response.

        Args:
            data: Raw API response dictionary.

        Returns:
            User instance with extracted fields.
        """
        return cls(
            id=data["id"],
            name=data.get("name"),
            avatar_url=data.get("avatar_url"),
            type=data.get("type", "person"),
            raw=data,
        )


@dataclass
class Comment:
    """Represents a Notion comment.

    Attributes:
        id: Unique identifier for the comment.
        parent: Parent object containing type and parent ID.
        discussion_id: ID of the discussion thread this comment belongs to.
        rich_text: List of rich text objects containing comment content.
        created_time: ISO 8601 timestamp of creation.
        raw: Original API response for future-proofing.
    """
    id: str
    parent: dict
    discussion_id: str
    rich_text: list[dict]
    created_time: str
    raw: dict

    @classmethod
    def from_api(cls, data: dict) -> "Comment":
        """Create a Comment from Notion API response.

        Args:
            data: Raw API response dictionary.

        Returns:
            Comment instance with extracted fields.
        """
        return cls(
            id=data["id"],
            parent=data.get("parent", {}),
            discussion_id=data.get("discussion_id", ""),
            rich_text=data.get("rich_text", []),
            created_time=data.get("created_time", ""),
            raw=data,
        )

    def plain_text(self) -> str:
        """Extract plain text from comment rich_text.

        Returns:
            Plain text content of the comment.
        """
        return extract_plain_text(self.rich_text)
