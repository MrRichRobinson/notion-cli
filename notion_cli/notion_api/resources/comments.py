"""
Notion Comments API resource module.

Provides functions for creating and listing comments on Notion pages and blocks.

API Reference: https://developers.notion.com/reference/comments

Important API Limitations:
- Comment capability must be enabled in integration settings (otherwise 403)
- Can only retrieve UNRESOLVED comments via API
- Cannot start new inline (block-level) discussion threads via API
- Cannot retrieve resolved comments via API
"""

from __future__ import annotations

from typing import Iterator

from notion_cli.notion_api.client import NotionClient, paginate
from notion_cli.notion_api.types import Comment


def create_comment(
    client: NotionClient,
    text: str,
    page_id: str | None = None,
    block_id: str | None = None,
    discussion_id: str | None = None,
) -> Comment:
    """
    Create a comment on a Notion page, block, or as a reply to a discussion.

    Two modes of operation:
    1. New comment on page/block: provide page_id OR block_id
    2. Reply to existing discussion: provide discussion_id

    Args:
        client: NotionClient instance for making API requests.
        text: Plain text content of the comment.
        page_id: ID of the page to comment on. Creates a new page-level comment.
        block_id: ID of the block to comment on. Note: This actually replies to
            an existing discussion on the block - cannot start new inline
            discussions via API.
        discussion_id: ID of an existing discussion to reply to. Use this to
            add replies to an existing comment thread.

    Returns:
        Comment: Created comment dataclass with raw API response preserved.

    Raises:
        ValueError: If none of page_id, block_id, or discussion_id is provided.
        PermissionError: If the integration lacks comment capability (403).
            Enable "Read comments" and "Insert comments" in integration settings.

    Example:
        # Create a new comment on a page
        comment = create_comment(
            client,
            text="This is a page-level comment",
            page_id="abc123"
        )

        # Reply to an existing discussion
        reply = create_comment(
            client,
            text="This is a reply",
            discussion_id=comment.discussion_id
        )

    Note:
        Cannot start new inline (block-level) discussion threads via the API.
        The block_id parameter is supported but will only work if there's
        already a discussion on that block.
    """
    body: dict = {
        "rich_text": [{"type": "text", "text": {"content": text}}]
    }

    if discussion_id:
        # Reply to existing discussion
        body["discussion_id"] = discussion_id
    elif page_id:
        # New comment on page
        body["parent"] = {"page_id": page_id}
    elif block_id:
        # This actually replies to existing discussion, not starts new one
        # API limitation: cannot start new inline discussions
        body["parent"] = {"block_id": block_id}
    else:
        raise ValueError("Must provide page_id, block_id, or discussion_id")

    response = client.post("comments", json_data=body)
    return Comment.from_api(response)


def list_comments(
    client: NotionClient,
    block_id: str,
    page_size: int = 100,
) -> Iterator[Comment]:
    """
    List comments on a block or page.

    Retrieves all unresolved comments on the specified block or page.
    Results are paginated and yielded one at a time.

    Args:
        client: NotionClient instance for making API requests.
        block_id: ID of the block or page to list comments for.
            Note: Pages are blocks in Notion, so passing a page_id works.
        page_size: Number of comments per API request (max 100).

    Yields:
        Comment: Comment dataclass for each unresolved comment.

    Raises:
        PermissionError: If the integration lacks comment capability (403).
            Enable "Read comments" in integration settings.

    Example:
        # List all comments on a page
        for comment in list_comments(client, page_id):
            print(f"{comment.id}: {comment.plain_text()}")

        # Collect all comments into a list
        all_comments = list(list_comments(client, page_id))

    Note:
        Only returns UNRESOLVED comments. Resolved comments are not accessible
        via the Notion API.
    """
    def get_page(cursor: str | None) -> dict:
        params: dict = {"block_id": block_id, "page_size": page_size}
        if cursor:
            params["start_cursor"] = cursor
        return client.get("comments", params=params)

    for item in paginate(get_page):
        yield Comment.from_api(item)
