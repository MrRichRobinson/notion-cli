"""
Tests for Notion API type definitions.
"""

import pytest
from notion_cli.notion_api.types import (
    Page,
    Database,
    DataSource,
    Block,
    User,
    Comment,
    extract_plain_text,
    extract_title,
)


class TestExtractPlainText:
    """Tests for extract_plain_text helper function."""

    def test_extract_plain_text(self):
        """Extract text from rich_text array."""
        rich_text = [
            {"type": "text", "plain_text": "Hello, "},
            {"type": "text", "plain_text": "world!"},
        ]
        assert extract_plain_text(rich_text) == "Hello, world!"

    def test_extract_plain_text_empty_list(self):
        """Handle empty rich_text array."""
        assert extract_plain_text([]) == ""

    def test_extract_plain_text_missing_plain_text(self):
        """Handle items without plain_text field."""
        rich_text = [
            {"type": "text"},
            {"type": "text", "plain_text": "test"},
        ]
        assert extract_plain_text(rich_text) == "test"

    def test_extract_title(self):
        """Extract title from title property array."""
        title_array = [
            {"type": "text", "plain_text": "My Database"}
        ]
        assert extract_title(title_array) == "My Database"


class TestPage:
    """Tests for Page dataclass."""

    def test_page_from_api(self, sample_page_response):
        """Parse Page from API response and preserve raw."""
        page = Page.from_api(sample_page_response)

        assert page.id == "12345678-1234-1234-1234-123456789abc"
        assert page.parent["type"] == "database_id"
        assert page.parent["database_id"] == "abcdef12-3456-7890-abcd-ef1234567890"
        assert "Name" in page.properties
        assert page.archived is False
        assert page.created_time == "2024-01-15T10:30:00.000Z"
        assert page.last_edited_time == "2024-01-15T12:00:00.000Z"
        assert page.raw == sample_page_response

    def test_to_dict_returns_raw(self, sample_page_response):
        """to_dict() returns the raw dict."""
        page = Page.from_api(sample_page_response)
        assert page.to_dict() == sample_page_response
        assert page.to_dict() is page.raw


class TestDataSource:
    """Tests for DataSource dataclass."""

    def test_data_source_from_api(self, sample_database_response):
        """Parse DataSource from API response (2025 model)."""
        ds_data = sample_database_response["data_sources"][0]
        data_source = DataSource.from_api(ds_data)

        assert data_source.id == "ds_12345678-abcd-1234-abcd-123456789abc"
        assert data_source.type == "default"
        assert "Name" in data_source.properties
        assert "Status" in data_source.properties
        assert data_source.raw == ds_data

    def test_data_source_preserves_schema(self, sample_database_response):
        """DataSource preserves full property schema."""
        ds_data = sample_database_response["data_sources"][0]
        data_source = DataSource.from_api(ds_data)

        status_prop = data_source.properties["Status"]
        assert status_prop["type"] == "select"
        assert len(status_prop["select"]["options"]) == 2


class TestDatabase:
    """Tests for Database dataclass."""

    def test_database_from_api(self, sample_database_response):
        """Parse Database from API response including data_sources (2025 model)."""
        database = Database.from_api(sample_database_response)

        assert database.id == "abcdef12-3456-7890-abcd-ef1234567890"
        assert database.title == "Test Database"
        assert database.parent["type"] == "page_id"
        assert database.archived is False
        assert database.raw == sample_database_response

        # Verify data_sources list (2025 model)
        assert len(database.data_sources) == 1
        assert isinstance(database.data_sources[0], DataSource)
        assert database.data_sources[0].type == "default"

    def test_database_extracts_title_from_rich_text(self):
        """Database extracts title from rich text array."""
        data = {
            "id": "test-id",
            "title": [
                {"type": "text", "plain_text": "Multi "},
                {"type": "text", "plain_text": "Part "},
                {"type": "text", "plain_text": "Title"},
            ],
            "parent": {},
            "data_sources": [],
            "archived": False,
        }
        database = Database.from_api(data)
        assert database.title == "Multi Part Title"


class TestBlock:
    """Tests for Block dataclass."""

    def test_block_from_api(self, sample_block_response):
        """Parse Block from API response with stable fields extracted."""
        block = Block.from_api(sample_block_response)

        assert block.id == "block-1234-5678-abcd-ef1234567890"
        assert block.type == "paragraph"
        assert block.parent["type"] == "page_id"
        assert block.has_children is False
        assert block.archived is False
        assert block.in_trash is False
        assert block.raw == sample_block_response

    def test_block_plain_text_paragraph(self, sample_block_response):
        """Extract plain text from paragraph block."""
        block = Block.from_api(sample_block_response)
        assert block.plain_text() == "Hello, world!"

    def test_block_plain_text_heading_1(self):
        """Extract plain text from heading_1 block."""
        data = {
            "id": "heading-block",
            "type": "heading_1",
            "parent": {"type": "page_id", "page_id": "test"},
            "has_children": False,
            "archived": False,
            "in_trash": False,
            "heading_1": {
                "rich_text": [{"type": "text", "plain_text": "Chapter One"}],
                "color": "default",
            },
        }
        block = Block.from_api(data)
        assert block.plain_text() == "Chapter One"

    def test_block_plain_text_heading_2(self):
        """Extract plain text from heading_2 block."""
        data = {
            "id": "heading-block",
            "type": "heading_2",
            "parent": {"type": "page_id", "page_id": "test"},
            "has_children": False,
            "archived": False,
            "in_trash": False,
            "heading_2": {
                "rich_text": [{"type": "text", "plain_text": "Section Title"}],
                "color": "default",
            },
        }
        block = Block.from_api(data)
        assert block.plain_text() == "Section Title"

    def test_block_plain_text_bulleted_list_item(self):
        """Extract plain text from bulleted_list_item block."""
        data = {
            "id": "list-block",
            "type": "bulleted_list_item",
            "parent": {"type": "page_id", "page_id": "test"},
            "has_children": False,
            "archived": False,
            "in_trash": False,
            "bulleted_list_item": {
                "rich_text": [{"type": "text", "plain_text": "List item content"}],
                "color": "default",
            },
        }
        block = Block.from_api(data)
        assert block.plain_text() == "List item content"

    def test_block_plain_text_unsupported_type(self):
        """Return empty string for unsupported block types."""
        data = {
            "id": "divider-block",
            "type": "divider",
            "parent": {"type": "page_id", "page_id": "test"},
            "has_children": False,
            "archived": False,
            "in_trash": False,
            "divider": {},
        }
        block = Block.from_api(data)
        assert block.plain_text() == ""


class TestUser:
    """Tests for User dataclass."""

    def test_user_from_api_person(self, sample_user_response):
        """Parse person user from API response."""
        user = User.from_api(sample_user_response)

        assert user.id == "user-1234-5678-abcd-ef1234567890"
        assert user.name == "Test User"
        assert user.avatar_url == "https://example.com/avatar.png"
        assert user.type == "person"
        assert user.raw == sample_user_response

    def test_user_from_api_bot(self):
        """Parse bot user from API response."""
        bot_data = {
            "object": "user",
            "id": "bot-1234-5678-abcd-ef1234567890",
            "type": "bot",
            "name": "Integration Bot",
            "avatar_url": None,
            "bot": {
                "owner": {"type": "workspace", "workspace": True}
            },
        }
        user = User.from_api(bot_data)

        assert user.id == "bot-1234-5678-abcd-ef1234567890"
        assert user.name == "Integration Bot"
        assert user.avatar_url is None
        assert user.type == "bot"
        assert user.raw == bot_data

    def test_user_optional_fields(self):
        """Handle user with missing optional fields."""
        minimal_data = {
            "object": "user",
            "id": "minimal-user-id",
            "type": "bot",
        }
        user = User.from_api(minimal_data)

        assert user.id == "minimal-user-id"
        assert user.name is None
        assert user.avatar_url is None
        assert user.type == "bot"


class TestComment:
    """Tests for Comment dataclass."""

    def test_comment_from_api(self, sample_comment_response):
        """Parse Comment from API response including discussion_id."""
        comment = Comment.from_api(sample_comment_response)

        assert comment.id == "comment-1234-5678-abcd-ef1234567890"
        assert comment.parent["type"] == "page_id"
        assert comment.discussion_id == "discussion-abcd-1234-5678-ef1234567890"
        assert len(comment.rich_text) == 1
        assert comment.created_time == "2024-01-15T14:30:00.000Z"
        assert comment.raw == sample_comment_response

    def test_comment_plain_text(self, sample_comment_response):
        """Extract plain text from comment."""
        comment = Comment.from_api(sample_comment_response)
        assert comment.plain_text() == "This is a test comment"

    def test_comment_plain_text_multi_part(self):
        """Extract plain text from multi-part comment."""
        data = {
            "id": "multi-comment",
            "parent": {"type": "page_id", "page_id": "test"},
            "discussion_id": "disc-123",
            "created_time": "2024-01-15T14:30:00.000Z",
            "rich_text": [
                {"type": "text", "plain_text": "Hello "},
                {"type": "mention", "plain_text": "@user"},
                {"type": "text", "plain_text": "!"},
            ],
        }
        comment = Comment.from_api(data)
        assert comment.plain_text() == "Hello @user!"
