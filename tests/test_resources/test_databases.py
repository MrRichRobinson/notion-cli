"""
Tests for Notion API database resource functions.

Tests the 2025 API model where databases are containers with data sources,
and queries go through data_sources endpoints.
"""

import pytest
from unittest.mock import MagicMock, patch, call

from notion_cli.notion_api.resources.databases import (
    create_database,
    get_database,
    update_database,
    query_database,
)
from notion_cli.notion_api.types import Database, DataSource, Page


@pytest.fixture
def mock_client():
    """Create a mock NotionClient."""
    return MagicMock()


@pytest.fixture
def sample_data_source():
    """Sample data source dict from API."""
    return {
        "id": "ds_12345678-abcd-1234-abcd-123456789abc",
        "type": "default",
        "properties": {
            "Name": {"id": "title", "type": "title", "title": {}},
            "Status": {
                "id": "status",
                "type": "select",
                "select": {
                    "options": [
                        {"id": "1", "name": "Todo", "color": "red"},
                        {"id": "2", "name": "Done", "color": "green"}
                    ]
                }
            }
        }
    }


@pytest.fixture
def sample_database_api_response(sample_data_source):
    """Sample database API response with data sources."""
    return {
        "object": "database",
        "id": "db_12345678-1234-1234-1234-123456789abc",
        "created_time": "2024-01-10T09:00:00.000Z",
        "last_edited_time": "2024-01-15T12:00:00.000Z",
        "title": [{"type": "text", "text": {"content": "Test Database"}, "plain_text": "Test Database"}],
        "parent": {
            "type": "page_id",
            "page_id": "parent-page-id-1234"
        },
        "data_sources": [sample_data_source],
        "archived": False,
    }


@pytest.fixture
def sample_page_api_response():
    """Sample page API response for query results."""
    return {
        "object": "page",
        "id": "page_12345678-1234-1234-1234-123456789abc",
        "created_time": "2024-01-15T10:30:00.000Z",
        "last_edited_time": "2024-01-15T12:00:00.000Z",
        "archived": False,
        "parent": {
            "type": "database_id",
            "database_id": "db_12345678-1234-1234-1234-123456789abc"
        },
        "properties": {
            "Name": {
                "id": "title",
                "type": "title",
                "title": [{"type": "text", "text": {"content": "Test Row"}}]
            },
            "Status": {
                "id": "status",
                "type": "select",
                "select": {"id": "1", "name": "Todo", "color": "red"}
            }
        },
    }


class TestCreateDatabase:
    """Tests for create_database function."""

    def test_create_database(self, mock_client, sample_database_api_response):
        """Test creating a database with initial data source schema."""
        mock_client.post.return_value = sample_database_api_response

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

        result = create_database(
            client=mock_client,
            parent_id="parent-page-id-1234",
            title="Test Database",
            initial_data_source=initial_data_source,
        )

        # Verify the API call (plain_text is not sent, it's only in responses)
        mock_client.post.assert_called_once_with(
            "databases",
            json_data={
                "parent": {"page_id": "parent-page-id-1234"},
                "title": [{"type": "text", "text": {"content": "Test Database"}}],
                "initial_data_source": initial_data_source,
            }
        )

        # Verify the result
        assert isinstance(result, Database)
        assert result.id == "db_12345678-1234-1234-1234-123456789abc"
        assert result.title == "Test Database"
        assert len(result.data_sources) == 1
        assert result.data_sources[0].id == "ds_12345678-abcd-1234-abcd-123456789abc"

    def test_create_database_schema_on_initial_data_source(self, mock_client, sample_database_api_response):
        """Test that schema is correctly passed in initial_data_source (2025 model)."""
        mock_client.post.return_value = sample_database_api_response

        # Complex schema with multiple property types
        initial_data_source = {
            "properties": {
                "Name": {"title": {}},
                "Description": {"rich_text": {}},
                "Priority": {
                    "number": {"format": "number"}
                },
                "Due Date": {"date": {}},
                "Tags": {
                    "multi_select": {
                        "options": [
                            {"name": "urgent", "color": "red"},
                            {"name": "low", "color": "gray"}
                        ]
                    }
                }
            }
        }

        create_database(
            client=mock_client,
            parent_id="parent-id",
            title="Complex DB",
            initial_data_source=initial_data_source,
        )

        # Verify initial_data_source was passed correctly
        call_args = mock_client.post.call_args
        assert call_args[1]["json_data"]["initial_data_source"] == initial_data_source


class TestGetDatabase:
    """Tests for get_database function."""

    def test_get_database(self, mock_client, sample_database_api_response):
        """Test retrieving a database by ID."""
        mock_client.get.return_value = sample_database_api_response

        result = get_database(mock_client, "db_12345678-1234-1234-1234-123456789abc")

        mock_client.get.assert_called_once_with(
            "databases/db_12345678-1234-1234-1234-123456789abc"
        )

        assert isinstance(result, Database)
        assert result.id == "db_12345678-1234-1234-1234-123456789abc"
        assert result.title == "Test Database"

    def test_get_database_returns_data_sources_list(self, mock_client, sample_database_api_response):
        """Test that get_database returns Database with data_sources list."""
        mock_client.get.return_value = sample_database_api_response

        result = get_database(mock_client, "db_12345678-1234-1234-1234-123456789abc")

        # Verify data_sources is populated
        assert len(result.data_sources) == 1
        ds = result.data_sources[0]
        assert isinstance(ds, DataSource)
        assert ds.id == "ds_12345678-abcd-1234-abcd-123456789abc"
        assert ds.type == "default"
        assert "Name" in ds.properties
        assert "Status" in ds.properties


class TestUpdateDatabase:
    """Tests for update_database function."""

    def test_update_database_title(self, mock_client, sample_database_api_response):
        """Test updating a database title."""
        updated_response = sample_database_api_response.copy()
        updated_response["title"] = [{"type": "text", "text": {"content": "Updated Title"}}]
        mock_client.patch.return_value = updated_response

        result = update_database(
            mock_client,
            "db_12345678-1234-1234-1234-123456789abc",
            title="Updated Title",
        )

        mock_client.patch.assert_called_once_with(
            "databases/db_12345678-1234-1234-1234-123456789abc",
            json_data={
                "title": [{"type": "text", "text": {"content": "Updated Title"}}]
            }
        )

        assert isinstance(result, Database)

    def test_update_database_no_changes(self, mock_client, sample_database_api_response):
        """Test update with no title sends empty body."""
        mock_client.patch.return_value = sample_database_api_response

        update_database(
            mock_client,
            "db_12345678-1234-1234-1234-123456789abc",
            title=None,
        )

        mock_client.patch.assert_called_once_with(
            "databases/db_12345678-1234-1234-1234-123456789abc",
            json_data={}
        )


class TestQueryDatabase:
    """Tests for query_database function."""

    def test_query_discovers_data_source(
        self, mock_client, sample_database_api_response, sample_page_api_response
    ):
        """Test that query discovers data source when not provided."""
        # First call: get database to discover data source
        mock_client.get.return_value = sample_database_api_response

        # Second call: query via data source
        mock_client.post.return_value = {
            "object": "list",
            "results": [sample_page_api_response],
            "has_more": False,
            "next_cursor": None,
        }

        results = list(query_database(mock_client, "db_12345678-1234-1234-1234-123456789abc"))

        # Verify GET was called to discover data source
        mock_client.get.assert_called_once_with(
            "databases/db_12345678-1234-1234-1234-123456789abc"
        )

        # Verify POST was called on data_sources endpoint
        mock_client.post.assert_called_once()
        call_args = mock_client.post.call_args
        assert call_args[0][0] == "data_sources/ds_12345678-abcd-1234-abcd-123456789abc/query"

        assert len(results) == 1
        assert isinstance(results[0], Page)

    def test_query_with_explicit_data_source(
        self, mock_client, sample_page_api_response
    ):
        """Test that explicit data_source_id skips discovery."""
        mock_client.post.return_value = {
            "object": "list",
            "results": [sample_page_api_response],
            "has_more": False,
            "next_cursor": None,
        }

        results = list(query_database(
            mock_client,
            "db_12345678-1234-1234-1234-123456789abc",
            data_source_id="ds_explicit-data-source-id"
        ))

        # Verify GET was NOT called (no discovery needed)
        mock_client.get.assert_not_called()

        # Verify POST was called with explicit data source ID
        call_args = mock_client.post.call_args
        assert call_args[0][0] == "data_sources/ds_explicit-data-source-id/query"

        assert len(results) == 1

    def test_query_with_filter(
        self, mock_client, sample_database_api_response, sample_page_api_response
    ):
        """Test that filter JSON is passed correctly."""
        mock_client.get.return_value = sample_database_api_response
        mock_client.post.return_value = {
            "object": "list",
            "results": [sample_page_api_response],
            "has_more": False,
            "next_cursor": None,
        }

        filter_condition = {
            "property": "Status",
            "select": {"equals": "Done"}
        }

        list(query_database(
            mock_client,
            "db_12345678-1234-1234-1234-123456789abc",
            filter=filter_condition,
        ))

        call_args = mock_client.post.call_args
        json_data = call_args[1]["json_data"]
        assert json_data["filter"] == filter_condition

    def test_query_with_sort(
        self, mock_client, sample_database_api_response, sample_page_api_response
    ):
        """Test that sort JSON is passed correctly."""
        mock_client.get.return_value = sample_database_api_response
        mock_client.post.return_value = {
            "object": "list",
            "results": [sample_page_api_response],
            "has_more": False,
            "next_cursor": None,
        }

        sorts = [
            {"property": "Created", "direction": "descending"},
            {"property": "Name", "direction": "ascending"}
        ]

        list(query_database(
            mock_client,
            "db_12345678-1234-1234-1234-123456789abc",
            sorts=sorts,
        ))

        call_args = mock_client.post.call_args
        json_data = call_args[1]["json_data"]
        assert json_data["sorts"] == sorts

    def test_query_pagination(
        self, mock_client, sample_database_api_response
    ):
        """Test that pagination iterates through all results."""
        mock_client.get.return_value = sample_database_api_response

        # Create multiple pages of results
        page1 = {
            "object": "page",
            "id": "page-1",
            "created_time": "2024-01-15T10:30:00.000Z",
            "last_edited_time": "2024-01-15T12:00:00.000Z",
            "archived": False,
            "parent": {"type": "database_id", "database_id": "db-id"},
            "properties": {},
        }
        page2 = {
            "object": "page",
            "id": "page-2",
            "created_time": "2024-01-15T10:30:00.000Z",
            "last_edited_time": "2024-01-15T12:00:00.000Z",
            "archived": False,
            "parent": {"type": "database_id", "database_id": "db-id"},
            "properties": {},
        }
        page3 = {
            "object": "page",
            "id": "page-3",
            "created_time": "2024-01-15T10:30:00.000Z",
            "last_edited_time": "2024-01-15T12:00:00.000Z",
            "archived": False,
            "parent": {"type": "database_id", "database_id": "db-id"},
            "properties": {},
        }

        # Simulate pagination: first call returns has_more=True with cursor
        mock_client.post.side_effect = [
            {
                "object": "list",
                "results": [page1, page2],
                "has_more": True,
                "next_cursor": "cursor_abc123",
            },
            {
                "object": "list",
                "results": [page3],
                "has_more": False,
                "next_cursor": None,
            },
        ]

        results = list(query_database(mock_client, "db-id"))

        # Verify all pages were returned
        assert len(results) == 3
        assert results[0].id == "page-1"
        assert results[1].id == "page-2"
        assert results[2].id == "page-3"

        # Verify pagination calls
        assert mock_client.post.call_count == 2

        # First call should not have cursor
        first_call = mock_client.post.call_args_list[0]
        assert "start_cursor" not in first_call[1]["json_data"]

        # Second call should have cursor
        second_call = mock_client.post.call_args_list[1]
        assert second_call[1]["json_data"]["start_cursor"] == "cursor_abc123"

    def test_query_empty_data_sources_raises_error(self, mock_client):
        """Test that querying a database with no data sources raises ValueError."""
        mock_client.get.return_value = {
            "object": "database",
            "id": "db-no-data-sources",
            "title": [{"type": "text", "text": {"content": "Empty DB"}}],
            "parent": {"type": "page_id", "page_id": "parent-id"},
            "data_sources": [],
            "archived": False,
        }

        with pytest.raises(ValueError, match="has no data sources"):
            list(query_database(mock_client, "db-no-data-sources"))

    def test_query_page_size(
        self, mock_client, sample_database_api_response, sample_page_api_response
    ):
        """Test that page_size is passed correctly."""
        mock_client.get.return_value = sample_database_api_response
        mock_client.post.return_value = {
            "object": "list",
            "results": [sample_page_api_response],
            "has_more": False,
            "next_cursor": None,
        }

        list(query_database(mock_client, "db-id", page_size=50))

        call_args = mock_client.post.call_args
        json_data = call_args[1]["json_data"]
        assert json_data["page_size"] == 50

    def test_query_with_filter_and_sort(
        self, mock_client, sample_database_api_response, sample_page_api_response
    ):
        """Test query with both filter and sort conditions."""
        mock_client.get.return_value = sample_database_api_response
        mock_client.post.return_value = {
            "object": "list",
            "results": [sample_page_api_response],
            "has_more": False,
            "next_cursor": None,
        }

        filter_condition = {"property": "Status", "select": {"equals": "Todo"}}
        sorts = [{"property": "Priority", "direction": "descending"}]

        list(query_database(
            mock_client,
            "db-id",
            filter=filter_condition,
            sorts=sorts,
        ))

        call_args = mock_client.post.call_args
        json_data = call_args[1]["json_data"]
        assert json_data["filter"] == filter_condition
        assert json_data["sorts"] == sorts
