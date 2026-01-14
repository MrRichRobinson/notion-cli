"""
Notion API Blocks resource module.

Provides functions for interacting with Notion blocks:
- Get, update, and delete individual blocks
- Get and append block children (page content)

Note: Pages are also blocks, so get_block_children works for page content.
"""

from typing import Iterator, Optional

from notion_cli.notion_api.client import NotionClient, paginate
from notion_cli.notion_api.types import Block


def get_block(client: NotionClient, block_id: str) -> Block:
    """
    Retrieve a block by ID.

    Args:
        client: NotionClient instance for API requests.
        block_id: The ID of the block to retrieve.

    Returns:
        Block dataclass with the block data.
    """
    response = client.get(f"blocks/{block_id}")
    return Block.from_api(response)


def update_block(client: NotionClient, block_id: str, content: dict) -> Block:
    """
    Update block content.

    The content format depends on the block type. For example, to update
    a paragraph block's text:
        content = {
            "paragraph": {
                "rich_text": [{"type": "text", "text": {"content": "New text"}}]
            }
        }

    Args:
        client: NotionClient instance for API requests.
        block_id: The ID of the block to update.
        content: Dictionary with block-specific content to update.

    Returns:
        Block dataclass with the updated block data.
    """
    response = client.patch(f"blocks/{block_id}", json_data=content)
    return Block.from_api(response)


def delete_block(client: NotionClient, block_id: str) -> Block:
    """
    Delete (archive) a block.

    Note: The Notion API returns the archived block, not None.

    Args:
        client: NotionClient instance for API requests.
        block_id: The ID of the block to delete.

    Returns:
        Block dataclass with the archived block data (archived=True).
    """
    response = client.delete(f"blocks/{block_id}")
    return Block.from_api(response)  # Returns Block, not None!


def get_block_children(
    client: NotionClient,
    block_id: str,
    recursive: bool = False,
) -> Iterator[Block]:
    """
    Get children of a block.

    Note: Pages are blocks, so this works for retrieving page content too.

    Args:
        client: NotionClient instance for API requests.
        block_id: The ID of the block (or page) to get children for.
        recursive: If True, recursively fetches nested children.

    Yields:
        Block dataclasses for each child block.
    """
    def get_page(cursor: str | None) -> dict:
        params = {"page_size": 100}
        if cursor:
            params["start_cursor"] = cursor
        return client.get(f"blocks/{block_id}/children", params=params)

    for item in paginate(get_page):
        block = Block.from_api(item)
        yield block

        if recursive and block.has_children:
            yield from get_block_children(client, block.id, recursive=True)


def append_block_children(
    client: NotionClient,
    parent_id: str,
    children: list[dict],
    after: Optional[str] = None,
) -> list[Block]:
    """
    Append children to a block or page.

    IMPORTANT: Uses PATCH method (not POST!).

    Auto-chunks if more than 100 children (Notion API limit).
    Note: Max 2 levels of nesting allowed per request.

    Args:
        client: NotionClient instance for API requests.
        parent_id: The ID of the parent block or page.
        children: List of child block definitions to append.
        after: Optional block ID to insert children after.

    Returns:
        List of Block dataclasses for the created blocks.
    """
    MAX_CHILDREN = 100
    results: list[Block] = []

    # Chunk children if needed
    for i in range(0, len(children), MAX_CHILDREN):
        chunk = children[i:i + MAX_CHILDREN]
        body: dict = {"children": chunk}

        if after:
            body["after"] = after

        # PATCH method (not POST!)
        response = client.patch(f"blocks/{parent_id}/children", json_data=body)

        for item in response.get("results", []):
            results.append(Block.from_api(item))

        # For subsequent chunks, insert after last block of previous chunk
        if results:
            after = results[-1].id

    return results
