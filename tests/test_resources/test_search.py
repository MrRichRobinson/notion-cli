"""
Tests for Search API resource module.
"""

import warnings
import pytest
from unittest.mock import MagicMock, patch

from notion_cli.notion_api.resources.search import search
from notion_cli.notion_api.types import DataSource, Page


class TestSearchQuery:
    """Tests for search query parameter."""

    def test_search_query(self, mock_env_api_key):
        """Query string is passed correctly to API."""
        from notion_cli.notion_api.client import NotionClient

        client = NotionClient()

        mock_response = MagicMock()
        mock_response.status_code = 200
        mock_response.json.return_value = {
            "results": [
                {
                    "object": "page",
                    "id": "page-123",
                    "parent": {"type": "workspace", "workspace": True},
                    "properties": {},
                    "archived": False,
                    "created_time": "2024-01-15T10:00:00.000Z",
                    "last_edited_time": "2024-01-15T12:00:00.000Z",
                }
            ],
            "has_more": False,
            "next_cursor": None,
        }

        with patch("notion_cli.notion_api.client._HTTP_CLIENT.request") as mock_request:
            with patch("notion_cli.notion_api.client.time.monotonic", return_value=0.0):
                mock_request.return_value = mock_response

                results = list(search(client, query="test query"))

                # Verify query was included in request body
                mock_request.assert_called_once()
                call_kwargs = mock_request.call_args
                request_body = call_kwargs.kwargs["json"]
                assert request_body["query"] == "test query"
                assert len(results) == 1
                assert isinstance(results[0], Page)


class TestSearchFilterPages:
    """Tests for filtering by page type."""

    def test_search_filter_pages(self, mock_env_api_key):
        """Filter value='page' is passed correctly."""
        from notion_cli.notion_api.client import NotionClient

        client = NotionClient()

        mock_response = MagicMock()
        mock_response.status_code = 200
        mock_response.json.return_value = {
            "results": [
                {
                    "object": "page",
                    "id": "page-456",
                    "parent": {"type": "database_id", "database_id": "db-123"},
                    "properties": {},
                    "archived": False,
                    "created_time": "2024-01-15T10:00:00.000Z",
                    "last_edited_time": "2024-01-15T12:00:00.000Z",
                }
            ],
            "has_more": False,
            "next_cursor": None,
        }

        with patch("notion_cli.notion_api.client._HTTP_CLIENT.request") as mock_request:
            with patch("notion_cli.notion_api.client.time.monotonic", return_value=0.0):
                mock_request.return_value = mock_response

                results = list(search(client, filter_type="page"))

                # Verify filter was included in request body
                mock_request.assert_called_once()
                call_kwargs = mock_request.call_args
                request_body = call_kwargs.kwargs["json"]
                assert request_body["filter"] == {"value": "page", "property": "object"}
                assert len(results) == 1
                assert isinstance(results[0], Page)


class TestSearchFilterDataSource:
    """Tests for filtering by data_source type (2025 API model)."""

    def test_search_filter_data_source(self, mock_env_api_key):
        """Filter value='data_source' is passed correctly (2025 model)."""
        from notion_cli.notion_api.client import NotionClient

        client = NotionClient()

        mock_response = MagicMock()
        mock_response.status_code = 200
        mock_response.json.return_value = {
            "results": [
                {
                    "object": "data_source",
                    "id": "ds-789",
                    "type": "default",
                    "properties": {
                        "Name": {"id": "title", "type": "title", "title": {}},
                    },
                }
            ],
            "has_more": False,
            "next_cursor": None,
        }

        with patch("notion_cli.notion_api.client._HTTP_CLIENT.request") as mock_request:
            with patch("notion_cli.notion_api.client.time.monotonic", return_value=0.0):
                mock_request.return_value = mock_response

                results = list(search(client, filter_type="data_source"))

                # Verify filter was included in request body
                mock_request.assert_called_once()
                call_kwargs = mock_request.call_args
                request_body = call_kwargs.kwargs["json"]
                assert request_body["filter"] == {"value": "data_source", "property": "object"}
                assert len(results) == 1
                assert isinstance(results[0], DataSource)


class TestSearchFilterDatabaseAlias:
    """Tests for backwards-compatible 'database' filter type."""

    def test_search_filter_database_alias(self, mock_env_api_key):
        """'database' filter type is converted to 'data_source' with deprecation warning."""
        from notion_cli.notion_api.client import NotionClient

        client = NotionClient()

        mock_response = MagicMock()
        mock_response.status_code = 200
        mock_response.json.return_value = {
            "results": [
                {
                    "object": "data_source",
                    "id": "ds-compat",
                    "type": "default",
                    "properties": {},
                }
            ],
            "has_more": False,
            "next_cursor": None,
        }

        with patch("notion_cli.notion_api.client._HTTP_CLIENT.request") as mock_request:
            with patch("notion_cli.notion_api.client.time.monotonic", return_value=0.0):
                mock_request.return_value = mock_response

                # Capture deprecation warning
                with warnings.catch_warnings(record=True) as w:
                    warnings.simplefilter("always")
                    results = list(search(client, filter_type="database"))

                    # Verify deprecation warning was issued
                    assert len(w) == 1
                    assert issubclass(w[0].category, DeprecationWarning)
                    assert "database" in str(w[0].message)
                    assert "data_source" in str(w[0].message)
                    assert "2025 API model" in str(w[0].message)

                # Verify the actual API call used 'data_source'
                mock_request.assert_called_once()
                call_kwargs = mock_request.call_args
                request_body = call_kwargs.kwargs["json"]
                assert request_body["filter"] == {"value": "data_source", "property": "object"}


class TestSearchPagination:
    """Tests for search pagination."""

    def test_search_pagination(self, mock_env_api_key):
        """Iterates all results across multiple pages."""
        from notion_cli.notion_api.client import NotionClient

        client = NotionClient()

        # First page response
        mock_response_1 = MagicMock()
        mock_response_1.status_code = 200
        mock_response_1.json.return_value = {
            "results": [
                {
                    "object": "page",
                    "id": "page-1",
                    "parent": {},
                    "properties": {},
                    "archived": False,
                    "created_time": "2024-01-15T10:00:00.000Z",
                    "last_edited_time": "2024-01-15T12:00:00.000Z",
                },
                {
                    "object": "page",
                    "id": "page-2",
                    "parent": {},
                    "properties": {},
                    "archived": False,
                    "created_time": "2024-01-15T10:00:00.000Z",
                    "last_edited_time": "2024-01-15T12:00:00.000Z",
                },
            ],
            "has_more": True,
            "next_cursor": "cursor-abc",
        }

        # Second page response
        mock_response_2 = MagicMock()
        mock_response_2.status_code = 200
        mock_response_2.json.return_value = {
            "results": [
                {
                    "object": "page",
                    "id": "page-3",
                    "parent": {},
                    "properties": {},
                    "archived": False,
                    "created_time": "2024-01-15T10:00:00.000Z",
                    "last_edited_time": "2024-01-15T12:00:00.000Z",
                },
            ],
            "has_more": False,
            "next_cursor": None,
        }

        with patch("notion_cli.notion_api.client._HTTP_CLIENT.request") as mock_request:
            with patch("notion_cli.notion_api.client.time.monotonic", return_value=0.0):
                mock_request.side_effect = [mock_response_1, mock_response_2]

                results = list(search(client, query="test"))

                # Verify all results were collected
                assert len(results) == 3
                assert results[0].id == "page-1"
                assert results[1].id == "page-2"
                assert results[2].id == "page-3"

                # Verify cursor was used in second request
                assert mock_request.call_count == 2
                second_call = mock_request.call_args_list[1]
                second_body = second_call.kwargs["json"]
                assert second_body["start_cursor"] == "cursor-abc"


class TestSearchWithSort:
    """Tests for search sort options."""

    def test_search_with_sort(self, mock_env_api_key):
        """Sort options are passed correctly to API."""
        from notion_cli.notion_api.client import NotionClient

        client = NotionClient()

        mock_response = MagicMock()
        mock_response.status_code = 200
        mock_response.json.return_value = {
            "results": [
                {
                    "object": "page",
                    "id": "page-sorted",
                    "parent": {},
                    "properties": {},
                    "archived": False,
                    "created_time": "2024-01-15T10:00:00.000Z",
                    "last_edited_time": "2024-01-15T12:00:00.000Z",
                }
            ],
            "has_more": False,
            "next_cursor": None,
        }

        with patch("notion_cli.notion_api.client._HTTP_CLIENT.request") as mock_request:
            with patch("notion_cli.notion_api.client.time.monotonic", return_value=0.0):
                mock_request.return_value = mock_response

                results = list(
                    search(
                        client,
                        sort_direction="descending",
                        sort_timestamp="last_edited_time",
                    )
                )

                # Verify sort was included in request body
                mock_request.assert_called_once()
                call_kwargs = mock_request.call_args
                request_body = call_kwargs.kwargs["json"]
                assert request_body["sort"] == {
                    "direction": "descending",
                    "timestamp": "last_edited_time",
                }
                assert len(results) == 1

    def test_search_sort_requires_both_params(self, mock_env_api_key):
        """Sort is only included when both direction and timestamp are provided."""
        from notion_cli.notion_api.client import NotionClient

        client = NotionClient()

        mock_response = MagicMock()
        mock_response.status_code = 200
        mock_response.json.return_value = {
            "results": [],
            "has_more": False,
            "next_cursor": None,
        }

        with patch("notion_cli.notion_api.client._HTTP_CLIENT.request") as mock_request:
            with patch("notion_cli.notion_api.client.time.monotonic", return_value=0.0):
                mock_request.return_value = mock_response

                # Only direction provided - no sort
                list(search(client, sort_direction="ascending"))
                first_body = mock_request.call_args.kwargs["json"]
                assert "sort" not in first_body

                mock_request.reset_mock()

                # Only timestamp provided - no sort
                list(search(client, sort_timestamp="last_edited_time"))
                second_body = mock_request.call_args.kwargs["json"]
                assert "sort" not in second_body


class TestSearchPageSize:
    """Tests for page_size parameter."""

    def test_search_page_size(self, mock_env_api_key):
        """Page size is passed correctly to API."""
        from notion_cli.notion_api.client import NotionClient

        client = NotionClient()

        mock_response = MagicMock()
        mock_response.status_code = 200
        mock_response.json.return_value = {
            "results": [],
            "has_more": False,
            "next_cursor": None,
        }

        with patch("notion_cli.notion_api.client._HTTP_CLIENT.request") as mock_request:
            with patch("notion_cli.notion_api.client.time.monotonic", return_value=0.0):
                mock_request.return_value = mock_response

                # Custom page size
                list(search(client, page_size=50))
                request_body = mock_request.call_args.kwargs["json"]
                assert request_body["page_size"] == 50

    def test_search_default_page_size(self, mock_env_api_key):
        """Default page size is 100."""
        from notion_cli.notion_api.client import NotionClient

        client = NotionClient()

        mock_response = MagicMock()
        mock_response.status_code = 200
        mock_response.json.return_value = {
            "results": [],
            "has_more": False,
            "next_cursor": None,
        }

        with patch("notion_cli.notion_api.client._HTTP_CLIENT.request") as mock_request:
            with patch("notion_cli.notion_api.client.time.monotonic", return_value=0.0):
                mock_request.return_value = mock_response

                # Default page size
                list(search(client))
                request_body = mock_request.call_args.kwargs["json"]
                assert request_body["page_size"] == 100
