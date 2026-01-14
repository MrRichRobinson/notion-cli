"""
Enhanced pagination helpers for Notion CLI.

Provides pagination utilities with limit support and recursive block traversal.
"""

from __future__ import annotations

from typing import Callable, Iterator, Optional, TypeVar

T = TypeVar('T')


def paginate_with_limit(
    fetch_page: Callable[[Optional[str]], dict],
    extract_results: Callable[[dict], list[T]],
    limit: Optional[int] = None,
) -> Iterator[T]:
    """
    Generic pagination helper for Notion API endpoints with limit support.

    Drains paginated endpoints by following next_cursor until exhausted
    or limit reached.

    Args:
        fetch_page: Function(cursor) -> API response dict
        extract_results: Function(response) -> list of items
        limit: Max items to yield (None = unlimited)

    Yields:
        Individual result items

    Example:
        def fetch(cursor):
            return client.search(query="test", start_cursor=cursor)

        for item in paginate_with_limit(fetch, lambda r: r['results'], limit=50):
            print(item['id'])
    """
    cursor = None
    yielded = 0

    while True:
        response = fetch_page(cursor)
        results = extract_results(response)

        for item in results:
            if limit is not None and yielded >= limit:
                return
            yield item
            yielded += 1

        if not response.get('has_more', False):
            return

        cursor = response.get('next_cursor')
        if cursor is None:
            return


def paginate_blocks(
    client,
    block_id: str,
    recursive: bool = False,
    max_depth: int = 10,
) -> Iterator[tuple[dict, int]]:
    """
    Paginate block children, optionally recursively.

    Yields blocks with their depth level for proper indentation in rendering.

    Args:
        client: NotionClient instance.
        block_id: ID of the parent block (or page).
        recursive: Whether to recurse into child blocks.
        max_depth: Maximum recursion depth to prevent infinite loops.

    Yields:
        (block, depth) tuples where block is the raw API response dict
        and depth is the nesting level (0 = top level).
    """
    def fetch_children(parent_id: str, depth: int) -> Iterator[tuple[dict, int]]:
        def fetch_page(cursor: Optional[str]) -> dict:
            params = {"page_size": 100}
            if cursor:
                params["start_cursor"] = cursor
            return client.get(f"blocks/{parent_id}/children", params=params)

        for block in paginate_with_limit(fetch_page, lambda r: r.get('results', [])):
            yield (block, depth)

            if recursive and block.get('has_children') and depth < max_depth:
                yield from fetch_children(block['id'], depth + 1)

    yield from fetch_children(block_id, 0)
