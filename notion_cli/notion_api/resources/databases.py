"""
Notion API database resource functions.

This module provides functions for interacting with Notion databases using
the 2025 API model where databases are containers with data sources.

Key differences from pre-2025 API:
- Databases have a list of data_sources, each with its own schema
- Schema is defined in initial_data_source when creating a database
- Queries go through data sources: POST /data_sources/{data_source_id}/query
- Database properties are accessed via data_sources[].properties, not top-level
"""

from typing import Iterator, Optional

from notion_cli.notion_api.client import NotionClient, paginate
from notion_cli.notion_api.types import Database, DataSource, Page


def create_database(
    client: NotionClient,
    parent_id: str,
    title: str,
    initial_data_source: dict,
) -> Database:
    """Create a new database with initial data source schema.

    In the 2025 API model, the schema is defined in the initial_data_source
    parameter rather than as top-level properties.

    Args:
        client: NotionClient instance for API calls.
        parent_id: ID of the parent page.
        title: Title for the new database.
        initial_data_source: Schema definition for the initial data source.
            Should include a 'properties' dict defining the database columns.

    Returns:
        Database instance with the created database, including data_sources.

    Example:
        initial_data_source = {
            "properties": {
                "Name": {"title": {}},
                "Status": {
                    "select": {
                        "options": [
                            {"name": "Todo", "color": "red"},
                            {"name": "Done", "color": "green"}
                        ]
                    }
                }
            }
        }
        db = create_database(client, parent_id, "My Tasks", initial_data_source)
    """
    body = {
        "parent": {"page_id": parent_id},
        "title": [{"type": "text", "text": {"content": title}}],
        "initial_data_source": initial_data_source,
    }
    response = client.post("databases", json_data=body)
    return Database.from_api(response)


def get_database(client: NotionClient, database_id: str) -> Database:
    """Retrieve a database by ID.

    Returns the database with its data_sources list, which contains
    the schema information in the 2025 API model.

    Args:
        client: NotionClient instance for API calls.
        database_id: ID of the database to retrieve.

    Returns:
        Database instance with data_sources list populated.
    """
    response = client.get(f"databases/{database_id}")
    return Database.from_api(response)


def update_database(
    client: NotionClient,
    database_id: str,
    title: str | None = None,
) -> Database:
    """Update a database title.

    Note: In the 2025 API model, schema updates are done through
    data source endpoints, not the database endpoint.

    Args:
        client: NotionClient instance for API calls.
        database_id: ID of the database to update.
        title: New title for the database (optional).

    Returns:
        Updated Database instance.
    """
    body: dict = {}
    if title:
        body["title"] = [{"type": "text", "text": {"content": title}}]
    response = client.patch(f"databases/{database_id}", json_data=body)
    return Database.from_api(response)


def query_database(
    client: NotionClient,
    database_id: str,
    filter: dict | None = None,
    sorts: list[dict] | None = None,
    page_size: int = 100,
    data_source_id: str | None = None,
) -> Iterator[Page]:
    """Query a database using the 2025 API model.

    In the 2025 model, queries go through data sources rather than
    directly through the database endpoint:
    - POST /data_sources/{data_source_id}/query

    If data_source_id is not provided, this function will:
    1. GET /databases/{database_id} to discover available data sources
    2. Use the first data source's ID
    3. POST /data_sources/{data_source_id}/query with the provided filters

    Args:
        client: NotionClient instance for API calls.
        database_id: ID of the database to query.
        filter: Filter conditions (optional). See Notion API docs for format.
        sorts: Sort specifications (optional). List of sort objects.
        page_size: Number of results per page (default 100, max 100).
        data_source_id: Override data source ID to query (optional).
            If not provided, will discover from database.

    Yields:
        Page instances for each row in the query results.

    Raises:
        ValueError: If the database has no data sources.

    Example:
        # Query with filter
        filter = {
            "property": "Status",
            "select": {"equals": "Done"}
        }
        for page in query_database(client, db_id, filter=filter):
            print(page.properties)

        # Query with sort
        sorts = [{"property": "Created", "direction": "descending"}]
        for page in query_database(client, db_id, sorts=sorts):
            print(page.properties)
    """
    # Step 1: Discover data source if not provided
    if not data_source_id:
        db = get_database(client, database_id)
        if not db.data_sources:
            raise ValueError(f"Database {database_id} has no data sources")
        data_source_id = db.data_sources[0].id

    # Step 2: Query via data source using pagination
    def get_page(cursor: str | None) -> dict:
        body: dict = {"page_size": page_size}
        if filter:
            body["filter"] = filter
        if sorts:
            body["sorts"] = sorts
        if cursor:
            body["start_cursor"] = cursor
        return client.post(f"data_sources/{data_source_id}/query", json_data=body)

    for item in paginate(get_page):
        yield Page.from_api(item)
