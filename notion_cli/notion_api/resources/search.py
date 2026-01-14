"""
Notion Search API resource module.

Provides functions for searching across the workspace.

API Reference: https://developers.notion.com/reference/post-search
"""

from __future__ import annotations

import warnings
from typing import Iterator, Union

from notion_cli.notion_api.client import NotionClient, paginate
from notion_cli.notion_api.types import DataSource, Page


def search(
    client: NotionClient,
    query: str | None = None,
    filter_type: str | None = None,
    sort_direction: str | None = None,
    sort_timestamp: str | None = None,
    page_size: int = 100,
) -> Iterator[Union[Page, DataSource]]:
    """
    Search across the workspace.

    Searches all pages and data sources that have been shared with the
    integration. Results are returned in relevance order by default.

    Args:
        client: NotionClient instance for making API requests.
        query: Search query text. If None, returns all accessible objects.
        filter_type: Filter results by object type:
            - "page": Only return pages
            - "data_source": Only return data sources (2025 API model)
            - "database": DEPRECATED - converted to "data_source" with warning
        sort_direction: Sort order - "ascending" or "descending".
            Only takes effect when sort_timestamp is also provided.
        sort_timestamp: Timestamp field to sort by - currently only
            "last_edited_time" is supported.
        page_size: Number of results per page (max 100, default 100).

    Yields:
        Page or DataSource objects matching the search criteria.

    Raises:
        ValidationError: If invalid filter_type, sort_direction, or sort_timestamp.
        RateLimitError: If rate limit is exceeded.

    Example:
        # Search for all pages containing "project"
        for result in search(client, query="project", filter_type="page"):
            print(f"Found: {result.id}")

        # Get all data sources, sorted by edit time
        for ds in search(
            client,
            filter_type="data_source",
            sort_direction="descending",
            sort_timestamp="last_edited_time",
        ):
            print(f"Data source: {ds.id}")

        # Search everything (no filter)
        for item in search(client, query="meeting notes"):
            if isinstance(item, Page):
                print(f"Page: {item.id}")
            elif isinstance(item, DataSource):
                print(f"DataSource: {item.id}")
    """
    # Handle backwards compatibility for filter_type
    actual_filter_type = filter_type
    if filter_type == "database":
        warnings.warn(
            "filter_type='database' is deprecated. Use 'data_source' instead (2025 API model).",
            DeprecationWarning,
            stacklevel=2,
        )
        actual_filter_type = "data_source"

    def get_page(cursor: str | None) -> dict:
        body: dict = {"page_size": page_size}
        if query:
            body["query"] = query
        if actual_filter_type:
            body["filter"] = {"value": actual_filter_type, "property": "object"}
        if sort_direction and sort_timestamp:
            body["sort"] = {"direction": sort_direction, "timestamp": sort_timestamp}
        if cursor:
            body["start_cursor"] = cursor
        return client.post("search", json_data=body)

    for item in paginate(get_page):
        if item.get("object") == "page":
            yield Page.from_api(item)
        elif item.get("object") == "data_source":
            yield DataSource.from_api(item)
        # Note: In practice, search returns pages. DataSource is for future-proofing.
