"""
Tests for the Pages resource module.

Tests cover all CRUD operations for Notion pages including:
- Creating pages under pages, databases, and data sources
- Retrieving pages by ID
- Updating page properties
- Archiving pages
"""

import pytest
from unittest.mock import MagicMock, patch

from notion_cli.notion_api.resources.pages import (
    create_page,
    get_page,
    update_page,
    archive_page,
)
from notion_cli.notion_api.types import Page


@pytest.fixture
def mock_client():
    """Create a mock NotionClient."""
    client = MagicMock()
    return client


@pytest.fixture
def page_api_response():
    """Standard page API response for testing."""
    return {
        "object": "page",
        "id": "page-1234-5678-abcd-ef1234567890",
        "created_time": "2024-01-15T10:30:00.000Z",
        "last_edited_time": "2024-01-15T12:00:00.000Z",
        "archived": False,
        "parent": {
            "type": "database_id",
            "database_id": "db-1234-5678-abcd-ef1234567890"
        },
        "properties": {
            "Name": {
                "id": "title",
                "type": "title",
                "title": [{"type": "text", "text": {"content": "Test Page"}, "plain_text": "Test Page"}]
            },
            "Status": {
                "id": "status",
                "type": "select",
                "select": {"id": "1", "name": "In Progress", "color": "blue"}
            }
        },
        "url": "https://www.notion.so/Test-Page-page12345678abcdef1234567890"
    }


@pytest.fixture
def archived_page_response(page_api_response):
    """Page response with archived=True."""
    response = page_api_response.copy()
    response["archived"] = True
    return response


class TestCreatePage:
    """Tests for create_page function."""

    def test_create_page_in_page(self, mock_client, page_api_response):
        """Create a page under another page (page_id parent)."""
        # Modify response to have page_id parent
        page_api_response["parent"] = {
            "type": "page_id",
            "page_id": "parent-1234-5678-abcd-ef1234567890"
        }
        mock_client.post.return_value = page_api_response

        properties = {
            "title": {"title": [{"text": {"content": "Child Page"}}]}
        }

        result = create_page(
            mock_client,
            parent_id="parent-1234-5678-abcd-ef1234567890",
            parent_type="page_id",
            properties=properties,
        )

        # Verify correct API call
        mock_client.post.assert_called_once_with(
            "pages",
            json_data={
                "parent": {"page_id": "parent-1234-5678-abcd-ef1234567890"},
                "properties": properties,
            }
        )

        # Verify return type
        assert isinstance(result, Page)
        assert result.id == "page-1234-5678-abcd-ef1234567890"
        assert result.parent["type"] == "page_id"

    def test_create_page_in_database(self, mock_client, page_api_response):
        """Create a page in a database (database_id parent)."""
        mock_client.post.return_value = page_api_response

        properties = {
            "Name": {"title": [{"text": {"content": "Database Item"}}]},
            "Status": {"select": {"name": "Todo"}}
        }

        result = create_page(
            mock_client,
            parent_id="db-1234-5678-abcd-ef1234567890",
            parent_type="database_id",
            properties=properties,
        )

        # Verify correct API call with database_id parent
        mock_client.post.assert_called_once_with(
            "pages",
            json_data={
                "parent": {"database_id": "db-1234-5678-abcd-ef1234567890"},
                "properties": properties,
            }
        )

        assert isinstance(result, Page)
        assert result.parent["type"] == "database_id"

    def test_create_page_in_data_source(self, mock_client, page_api_response):
        """Create a page in a data source (2025 API model)."""
        # Modify response to have data_source_id parent
        page_api_response["parent"] = {
            "type": "data_source_id",
            "data_source_id": "ds-1234-5678-abcd-ef1234567890"
        }
        mock_client.post.return_value = page_api_response

        properties = {
            "Name": {"title": [{"text": {"content": "Data Source Item"}}]}
        }

        result = create_page(
            mock_client,
            parent_id="ds-1234-5678-abcd-ef1234567890",
            parent_type="data_source_id",
            properties=properties,
        )

        # Verify correct API call with data_source_id parent
        mock_client.post.assert_called_once_with(
            "pages",
            json_data={
                "parent": {"data_source_id": "ds-1234-5678-abcd-ef1234567890"},
                "properties": properties,
            }
        )

        assert isinstance(result, Page)
        assert result.parent["type"] == "data_source_id"

    def test_create_page_with_children(self, mock_client, page_api_response):
        """Create a page with initial block content."""
        mock_client.post.return_value = page_api_response

        properties = {
            "title": {"title": [{"text": {"content": "Page with Content"}}]}
        }
        children = [
            {
                "object": "block",
                "type": "paragraph",
                "paragraph": {
                    "rich_text": [{"text": {"content": "Hello, world!"}}]
                }
            },
            {
                "object": "block",
                "type": "heading_2",
                "heading_2": {
                    "rich_text": [{"text": {"content": "Section 1"}}]
                }
            }
        ]

        result = create_page(
            mock_client,
            parent_id="parent-page-id",
            parent_type="page_id",
            properties=properties,
            children=children,
        )

        # Verify children included in API call
        mock_client.post.assert_called_once_with(
            "pages",
            json_data={
                "parent": {"page_id": "parent-page-id"},
                "properties": properties,
                "children": children,
            }
        )

        assert isinstance(result, Page)

    def test_create_page_without_children(self, mock_client, page_api_response):
        """Create a page without children (children omitted from request)."""
        mock_client.post.return_value = page_api_response

        properties = {"title": {"title": [{"text": {"content": "Empty Page"}}]}}

        create_page(
            mock_client,
            parent_id="parent-id",
            parent_type="page_id",
            properties=properties,
            children=None,  # Explicitly None
        )

        # Verify children NOT included in API call when None
        call_args = mock_client.post.call_args
        assert "children" not in call_args.kwargs["json_data"]

    def test_create_page_empty_children_list(self, mock_client, page_api_response):
        """Create a page with empty children list (still omitted from request)."""
        mock_client.post.return_value = page_api_response

        properties = {"title": {"title": [{"text": {"content": "Empty Page"}}]}}

        create_page(
            mock_client,
            parent_id="parent-id",
            parent_type="page_id",
            properties=properties,
            children=[],  # Empty list is falsy
        )

        # Verify children NOT included when empty list
        call_args = mock_client.post.call_args
        assert "children" not in call_args.kwargs["json_data"]


class TestGetPage:
    """Tests for get_page function."""

    def test_get_page(self, mock_client, page_api_response):
        """Retrieve a page by ID."""
        mock_client.get.return_value = page_api_response

        result = get_page(mock_client, "page-1234-5678-abcd-ef1234567890")

        # Verify correct API call
        mock_client.get.assert_called_once_with("pages/page-1234-5678-abcd-ef1234567890")

        # Verify return type and data
        assert isinstance(result, Page)
        assert result.id == "page-1234-5678-abcd-ef1234567890"
        assert result.archived is False
        assert result.parent["type"] == "database_id"
        assert "Name" in result.properties
        assert "Status" in result.properties

    def test_get_page_preserves_raw(self, mock_client, page_api_response):
        """Verify raw API response is preserved in Page dataclass."""
        mock_client.get.return_value = page_api_response

        result = get_page(mock_client, "page-id")

        # Raw should contain entire original response
        assert result.raw == page_api_response
        assert result.raw["url"] == "https://www.notion.so/Test-Page-page12345678abcdef1234567890"
        assert result.raw["object"] == "page"

    def test_get_page_timestamps(self, mock_client, page_api_response):
        """Verify timestamps are correctly extracted."""
        mock_client.get.return_value = page_api_response

        result = get_page(mock_client, "page-id")

        assert result.created_time == "2024-01-15T10:30:00.000Z"
        assert result.last_edited_time == "2024-01-15T12:00:00.000Z"


class TestUpdatePage:
    """Tests for update_page function."""

    def test_update_page(self, mock_client, page_api_response):
        """Update page properties using PATCH."""
        # Modify response to reflect update
        page_api_response["properties"]["Status"]["select"]["name"] = "Done"
        mock_client.patch.return_value = page_api_response

        properties = {
            "Status": {"select": {"name": "Done"}}
        }

        result = update_page(
            mock_client,
            page_id="page-1234-5678-abcd-ef1234567890",
            properties=properties,
        )

        # Verify correct PATCH call
        mock_client.patch.assert_called_once_with(
            "pages/page-1234-5678-abcd-ef1234567890",
            json_data={"properties": properties}
        )

        assert isinstance(result, Page)
        assert result.properties["Status"]["select"]["name"] == "Done"

    def test_update_page_multiple_properties(self, mock_client, page_api_response):
        """Update multiple properties at once."""
        mock_client.patch.return_value = page_api_response

        properties = {
            "Name": {"title": [{"text": {"content": "Updated Title"}}]},
            "Status": {"select": {"name": "Done"}},
            "Priority": {"number": 1}
        }

        update_page(
            mock_client,
            page_id="page-id",
            properties=properties,
        )

        # Verify all properties included in request
        call_args = mock_client.patch.call_args
        assert call_args.kwargs["json_data"]["properties"] == properties

    def test_update_page_empty_properties(self, mock_client, page_api_response):
        """Update with empty properties dict (valid but no-op)."""
        mock_client.patch.return_value = page_api_response

        update_page(
            mock_client,
            page_id="page-id",
            properties={},
        )

        mock_client.patch.assert_called_once_with(
            "pages/page-id",
            json_data={"properties": {}}
        )


class TestArchivePage:
    """Tests for archive_page function."""

    def test_archive_page(self, mock_client, archived_page_response):
        """Archive a page sets archived=True."""
        mock_client.patch.return_value = archived_page_response

        result = archive_page(mock_client, "page-1234-5678-abcd-ef1234567890")

        # Verify correct PATCH call with archived=True
        mock_client.patch.assert_called_once_with(
            "pages/page-1234-5678-abcd-ef1234567890",
            json_data={"archived": True}
        )

        assert isinstance(result, Page)
        assert result.archived is True

    def test_archive_page_returns_page_object(self, mock_client, archived_page_response):
        """Verify archive returns proper Page dataclass."""
        mock_client.patch.return_value = archived_page_response

        result = archive_page(mock_client, "page-id")

        # Should return full Page object, not just confirmation
        assert isinstance(result, Page)
        assert result.id == "page-1234-5678-abcd-ef1234567890"
        assert result.properties is not None
        assert result.raw == archived_page_response


class TestPageDataclassIntegration:
    """Integration tests verifying Page dataclass behavior with resources."""

    def test_page_to_dict_returns_raw(self, mock_client, page_api_response):
        """Verify Page.to_dict() returns the raw API response."""
        mock_client.get.return_value = page_api_response

        page = get_page(mock_client, "page-id")

        assert page.to_dict() == page_api_response

    def test_create_and_get_page_consistency(self, mock_client, page_api_response):
        """Verify create and get return equivalent Page objects."""
        mock_client.post.return_value = page_api_response
        mock_client.get.return_value = page_api_response

        created = create_page(
            mock_client,
            parent_id="db-id",
            parent_type="database_id",
            properties={}
        )
        retrieved = get_page(mock_client, "page-id")

        # Both should produce equivalent Page objects
        assert created.id == retrieved.id
        assert created.archived == retrieved.archived
        assert created.raw == retrieved.raw
