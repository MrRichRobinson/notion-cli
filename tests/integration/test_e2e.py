"""
End-to-end integration tests for Notion CLI.

These tests verify the full integration with the Notion API.
They require a valid NOTION_API_KEY and appropriate test resources.

Run with: pytest -m integration
Skip with: pytest -m "not integration"

Environment variables:
    NOTION_API_KEY: Required - Notion integration token
    NOTION_TEST_DATABASE_ID: Required for database tests (e.g., Company Documents)
"""

from datetime import datetime

import pytest

from notion_cli.notion_api.errors import NotFoundError
from notion_cli.notion_api.resources.databases import query_database
from notion_cli.notion_api.resources.pages import create_page, get_page, archive_page
from notion_cli.notion_api.types import Page


@pytest.mark.integration
class TestDatabaseOperations:
    """Real API tests for database operations."""

    def test_query_database_returns_results(self, notion_client, test_database_id):
        """Verify we can query a database and get results."""
        results_iter = query_database(notion_client, test_database_id, page_size=5)
        first_result = next(results_iter, None)

        assert first_result is not None, "Database should have at least one row"
        assert isinstance(first_result, Page)
        assert first_result.id is not None
        assert first_result.properties is not None

    def test_discover_title_property(self, notion_client, test_database_id):
        """Verify we can discover the title property name from a database row."""
        results_iter = query_database(notion_client, test_database_id, page_size=1)
        first_result = next(results_iter, None)

        assert first_result is not None, "Database should have at least one row"

        # Find the title property
        title_prop_name = None
        for name, val in first_result.properties.items():
            if val.get("type") == "title":
                title_prop_name = name
                break

        assert title_prop_name is not None, "Database should have a title property"

    def test_create_and_archive_page_in_database(self, notion_client, test_database_id):
        """Create a page in a database, then archive it (cleanup)."""
        # First, discover the title property name
        results_iter = query_database(notion_client, test_database_id, page_size=1)
        first_result = next(results_iter, None)

        title_prop_name = "Name"  # Default
        if first_result:
            for name, val in first_result.properties.items():
                if val.get("type") == "title":
                    title_prop_name = name
                    break

        # Create the page
        timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        page = create_page(
            notion_client,
            parent_id=test_database_id,
            parent_type="database_id",
            properties={
                title_prop_name: {
                    "title": [{"type": "text", "text": {"content": f"Integration Test - {timestamp}"}}]
                }
            }
        )

        assert page is not None
        assert page.id is not None
        assert "notion.so" in page.raw.get("url", "")

        # Verify we can retrieve it
        retrieved = get_page(notion_client, page.id)
        assert retrieved.id == page.id

        # Clean up by archiving
        archived = archive_page(notion_client, page.id)
        assert archived.archived is True


@pytest.mark.integration
class TestErrorHandling:
    """Test real API error handling."""

    def test_invalid_page_id_raises_not_found(self, notion_client):
        """Non-existent page ID should raise NotFoundError."""
        fake_id = "00000000-0000-0000-0000-000000000000"
        with pytest.raises(NotFoundError):
            get_page(notion_client, fake_id)

    def test_invalid_database_query_raises_not_found(self, notion_client):
        """Non-existent database ID should raise NotFoundError."""
        fake_id = "00000000-0000-0000-0000-000000000000"
        with pytest.raises(NotFoundError):
            # Need to consume the generator to trigger the API call
            list(query_database(notion_client, fake_id, page_size=1))


@pytest.mark.integration
class TestTimeoutHandling:
    """Verify timeout configuration works on large operations."""

    def test_database_query_completes_without_timeout(self, notion_client, test_database_id):
        """
        Query should complete without timeout error.

        With the 60s default timeout, even large databases should work.
        """
        import time

        start = time.time()
        results_iter = query_database(notion_client, test_database_id, page_size=1)
        first_result = next(results_iter, None)
        elapsed = time.time() - start

        assert first_result is not None, "Should get at least one result"
        assert elapsed < 60, "Query should complete within timeout"


@pytest.mark.integration
class TestCLICommands:
    """Test CLI commands work end-to-end."""

    def test_databases_schema_command(self, notion_client, test_database_id):
        """
        Test that we can get schema from a database.

        This indirectly tests the CLI command logic by using the same approach.
        """
        results_iter = query_database(notion_client, test_database_id, page_size=1)
        first_result = next(results_iter, None)

        assert first_result is not None
        properties = first_result.properties
        assert len(properties) > 0, "Database should have properties"

        # Verify we can extract property types
        for prop_name, prop_val in properties.items():
            prop_type = prop_val.get("type")
            assert prop_type is not None, f"Property {prop_name} should have a type"

    def test_pages_create_in_db_logic(self, notion_client, test_database_id):
        """
        Test the create-in-db command logic end-to-end.

        Creates a page with auto-discovered title property, then archives it.
        """
        # Step 1: Discover title property (same as CLI does)
        title_prop_name = "Name"
        results_iter = query_database(notion_client, test_database_id, page_size=1)
        first_result = next(results_iter, None)
        if first_result:
            for prop_name, prop_val in first_result.properties.items():
                if prop_val.get("type") == "title":
                    title_prop_name = prop_name
                    break

        # Step 2: Create page
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        page = create_page(
            notion_client,
            parent_id=test_database_id,
            parent_type="database_id",
            properties={
                title_prop_name: {
                    "title": [{"type": "text", "text": {"content": f"CLI Logic Test {timestamp}"}}]
                }
            }
        )

        assert page is not None
        assert page.raw.get("url") is not None

        # Step 3: Clean up
        archive_page(notion_client, page.id)
