"""
Pytest configuration and fixtures for integration tests.

Integration tests require a real Notion API key and access to test resources.
Tests are skipped by default unless NOTION_API_KEY is set in the environment.
"""

import os

import pytest

from notion_cli.notion_api.client import NotionClient


def pytest_collection_modifyitems(config, items):
    """
    Skip all integration tests unless NOTION_API_KEY is set.

    This allows running `pytest` without integration tests by default,
    while still supporting `pytest -m integration` when the API key is available.
    """
    skip_integration = pytest.mark.skip(
        reason="Integration tests require NOTION_API_KEY environment variable"
    )

    for item in items:
        if "integration" in item.keywords:
            if not os.environ.get("NOTION_API_KEY"):
                item.add_marker(skip_integration)


@pytest.fixture(scope="session")
def notion_api_key():
    """
    Get the Notion API key from environment.

    Returns:
        The API key string.

    Raises:
        pytest.skip: If NOTION_API_KEY is not set.
    """
    api_key = os.environ.get("NOTION_API_KEY")
    if not api_key:
        pytest.skip("NOTION_API_KEY environment variable not set")
    return api_key


@pytest.fixture(scope="session")
def notion_client(notion_api_key):
    """
    Create a NotionClient instance with the real API key.

    This fixture has session scope to reuse the client across tests,
    which is more efficient and respects rate limits.

    Returns:
        A configured NotionClient instance.
    """
    return NotionClient(api_key=notion_api_key)


@pytest.fixture(scope="session")
def test_page_id():
    """
    Get a test page ID from environment.

    The test page should be a page that the integration has access to.
    It will be used for read operations in tests.

    Returns:
        The page ID string.

    Raises:
        pytest.skip: If NOTION_TEST_PAGE_ID is not set.
    """
    page_id = os.environ.get("NOTION_TEST_PAGE_ID")
    if not page_id:
        pytest.skip("NOTION_TEST_PAGE_ID environment variable not set")
    return page_id


@pytest.fixture(scope="session")
def test_database_id():
    """
    Get a test database ID from environment.

    The test database should be a database that the integration has access to.
    It will be used for query operations in tests.

    Returns:
        The database ID string.

    Raises:
        pytest.skip: If NOTION_TEST_DATABASE_ID is not set.
    """
    database_id = os.environ.get("NOTION_TEST_DATABASE_ID")
    if not database_id:
        pytest.skip("NOTION_TEST_DATABASE_ID environment variable not set")
    return database_id


@pytest.fixture(scope="session")
def test_parent_page_id():
    """
    Get a parent page ID for creating test resources.

    This page will be used as a parent when creating new pages/databases
    during integration tests. The integration must have 'Insert content'
    permission on this page.

    Returns:
        The parent page ID string.

    Raises:
        pytest.skip: If NOTION_TEST_PARENT_PAGE_ID is not set.
    """
    parent_id = os.environ.get("NOTION_TEST_PARENT_PAGE_ID")
    if not parent_id:
        pytest.skip("NOTION_TEST_PARENT_PAGE_ID environment variable not set")
    return parent_id
