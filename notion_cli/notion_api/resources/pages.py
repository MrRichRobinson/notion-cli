"""
Notion Pages API resource module.

Provides functions for creating, retrieving, updating, and archiving Notion pages.

API Reference: https://developers.notion.com/reference/page
"""

from __future__ import annotations

from typing import Any

from notion_cli.notion_api.client import NotionClient
from notion_cli.notion_api.types import Page


def create_page(
    client: NotionClient,
    parent_id: str,
    parent_type: str,
    properties: dict[str, Any],
    children: list[dict[str, Any]] | None = None,
) -> Page:
    """
    Create a new page in Notion.

    Args:
        client: NotionClient instance for making API requests.
        parent_id: ID of the parent page, database, or data source.
        parent_type: Type of parent - must be one of:
            - "page_id": Page as parent
            - "database_id": Database as parent
            - "data_source_id": Data source as parent (2025 API model)
        properties: Page properties dictionary. Format varies by property type:
            - title: {"title": [{"text": {"content": "Page Title"}}]}
            - rich_text: {"rich_text": [{"text": {"content": "Text"}}]}
            - number: {"number": 42}
            - select: {"select": {"name": "Option"}}
            - etc.
        children: Optional list of block objects to add as page content.
            To add content after creation, use blocks.append_block_children().

    Returns:
        Page: Created page dataclass with raw API response preserved.

    Example:
        # Create page in a database
        page = create_page(
            client,
            parent_id="abc123",
            parent_type="database_id",
            properties={
                "Name": {"title": [{"text": {"content": "My Page"}}]},
                "Status": {"select": {"name": "In Progress"}}
            }
        )

        # Create page under another page with initial content
        page = create_page(
            client,
            parent_id="def456",
            parent_type="page_id",
            properties={
                "title": {"title": [{"text": {"content": "Child Page"}}]}
            },
            children=[
                {
                    "object": "block",
                    "type": "paragraph",
                    "paragraph": {
                        "rich_text": [{"text": {"content": "Hello!"}}]
                    }
                }
            ]
        )
    """
    body: dict[str, Any] = {
        "parent": {parent_type: parent_id},
        "properties": properties,
    }

    if children:
        body["children"] = children

    response = client.post("pages", json_data=body)
    return Page.from_api(response)


def get_page(client: NotionClient, page_id: str) -> Page:
    """
    Retrieve a page by ID.

    Args:
        client: NotionClient instance for making API requests.
        page_id: The ID of the page to retrieve.

    Returns:
        Page: Page dataclass with raw API response preserved.

    Raises:
        NotFoundError: If the page does not exist or is not accessible.
        PermissionError: If the integration lacks access to the page.

    Example:
        page = get_page(client, "12345678-1234-1234-1234-123456789abc")
        print(f"Page archived: {page.archived}")
        print(f"Properties: {page.properties}")
    """
    response = client.get(f"pages/{page_id}")
    return Page.from_api(response)


def update_page(
    client: NotionClient,
    page_id: str,
    properties: dict[str, Any],
) -> Page:
    """
    Update page properties.

    Note: This only updates page properties (metadata). To update page content
    (body blocks), use blocks.update_block() or blocks.append_block_children().

    Args:
        client: NotionClient instance for making API requests.
        page_id: The ID of the page to update.
        properties: Dictionary of properties to update. Only include properties
            that should be changed; omitted properties remain unchanged.

    Returns:
        Page: Updated page dataclass with raw API response preserved.

    Raises:
        NotFoundError: If the page does not exist or is not accessible.
        PermissionError: If the integration lacks write access to the page.
        ValidationError: If property values are invalid.

    Example:
        # Update a single property
        updated = update_page(
            client,
            page_id="abc123",
            properties={
                "Status": {"select": {"name": "Done"}}
            }
        )

        # Update multiple properties
        updated = update_page(
            client,
            page_id="abc123",
            properties={
                "Name": {"title": [{"text": {"content": "New Title"}}]},
                "Priority": {"number": 1},
                "Tags": {"multi_select": [{"name": "urgent"}]}
            }
        )
    """
    response = client.patch(
        f"pages/{page_id}",
        json_data={"properties": properties},
    )
    return Page.from_api(response)


def archive_page(client: NotionClient, page_id: str) -> Page:
    """
    Archive a page (soft delete).

    Archived pages can be restored in the Notion UI. To permanently delete,
    users must use the Notion UI to empty trash.

    Args:
        client: NotionClient instance for making API requests.
        page_id: The ID of the page to archive.

    Returns:
        Page: Archived page dataclass with archived=True.

    Raises:
        NotFoundError: If the page does not exist or is not accessible.
        PermissionError: If the integration lacks write access to the page.

    Example:
        archived = archive_page(client, "abc123")
        assert archived.archived is True
    """
    response = client.patch(
        f"pages/{page_id}",
        json_data={"archived": True},
    )
    return Page.from_api(response)
