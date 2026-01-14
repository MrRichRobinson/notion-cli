"""
Pytest configuration and shared fixtures for Notion CLI tests.
"""

import os
import pytest
from unittest.mock import MagicMock


@pytest.fixture
def mock_api_key():
    """Provide a mock API key for testing."""
    return "secret_test_key_1234567890abcdef"


@pytest.fixture
def mock_env_api_key(monkeypatch, mock_api_key):
    """Set up environment with mock API key."""
    monkeypatch.setenv("NOTION_API_KEY", mock_api_key)
    return mock_api_key


@pytest.fixture
def clean_env(monkeypatch):
    """Remove Notion-related environment variables."""
    monkeypatch.delenv("NOTION_API_KEY", raising=False)
    monkeypatch.delenv("NOTION_API_VERSION", raising=False)
    monkeypatch.delenv("NOTION_RATE_LIMIT_RPS", raising=False)


@pytest.fixture
def temp_config_dir(tmp_path, monkeypatch):
    """Create a temporary config directory."""
    config_dir = tmp_path / ".notion"
    config_dir.mkdir()

    # Patch the config module to use temp directory
    monkeypatch.setattr(
        "notion_cli.notion_api.config.CONFIG_DIR", config_dir
    )
    monkeypatch.setattr(
        "notion_cli.notion_api.config.CONFIG_FILE", config_dir / "config.json"
    )

    return config_dir


@pytest.fixture
def sample_page_response():
    """Sample Notion page API response."""
    return {
        "object": "page",
        "id": "12345678-1234-1234-1234-123456789abc",
        "created_time": "2024-01-15T10:30:00.000Z",
        "last_edited_time": "2024-01-15T12:00:00.000Z",
        "archived": False,
        "parent": {
            "type": "database_id",
            "database_id": "abcdef12-3456-7890-abcd-ef1234567890"
        },
        "properties": {
            "Name": {
                "id": "title",
                "type": "title",
                "title": [{"type": "text", "text": {"content": "Test Page"}, "plain_text": "Test Page"}]
            }
        },
        "url": "https://www.notion.so/Test-Page-12345678123412341234123456789abc"
    }


@pytest.fixture
def sample_database_response():
    """Sample Notion database API response (2025 model with data sources)."""
    return {
        "object": "database",
        "id": "abcdef12-3456-7890-abcd-ef1234567890",
        "created_time": "2024-01-10T09:00:00.000Z",
        "last_edited_time": "2024-01-15T12:00:00.000Z",
        "title": [{"type": "text", "text": {"content": "Test Database"}, "plain_text": "Test Database"}],
        "parent": {
            "type": "page_id",
            "page_id": "11111111-2222-3333-4444-555555555555"
        },
        "data_sources": [
            {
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
        ],
        "archived": False,
        "is_inline": False
    }


@pytest.fixture
def sample_block_response():
    """Sample Notion block API response."""
    return {
        "object": "block",
        "id": "block-1234-5678-abcd-ef1234567890",
        "parent": {
            "type": "page_id",
            "page_id": "12345678-1234-1234-1234-123456789abc"
        },
        "created_time": "2024-01-15T10:30:00.000Z",
        "last_edited_time": "2024-01-15T12:00:00.000Z",
        "has_children": False,
        "archived": False,
        "in_trash": False,
        "type": "paragraph",
        "paragraph": {
            "rich_text": [
                {"type": "text", "text": {"content": "Hello, world!"}, "plain_text": "Hello, world!"}
            ],
            "color": "default"
        }
    }


@pytest.fixture
def sample_user_response():
    """Sample Notion user API response."""
    return {
        "object": "user",
        "id": "user-1234-5678-abcd-ef1234567890",
        "type": "person",
        "name": "Test User",
        "avatar_url": "https://example.com/avatar.png",
        "person": {
            "email": "test@example.com"
        }
    }


@pytest.fixture
def sample_comment_response():
    """Sample Notion comment API response."""
    return {
        "object": "comment",
        "id": "comment-1234-5678-abcd-ef1234567890",
        "parent": {
            "type": "page_id",
            "page_id": "12345678-1234-1234-1234-123456789abc"
        },
        "discussion_id": "discussion-abcd-1234-5678-ef1234567890",
        "created_time": "2024-01-15T14:30:00.000Z",
        "rich_text": [
            {"type": "text", "text": {"content": "This is a test comment"}, "plain_text": "This is a test comment"}
        ]
    }


# Markers for test categorization
def pytest_configure(config):
    """Register custom markers."""
    config.addinivalue_line(
        "markers", "integration: mark test as integration test (requires API key)"
    )
    config.addinivalue_line(
        "markers", "slow: mark test as slow running"
    )
