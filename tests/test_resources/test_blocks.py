"""
Tests for Blocks resource module.
"""

import pytest
from unittest.mock import MagicMock, patch, call

from notion_cli.notion_api.resources.blocks import (
    get_block,
    update_block,
    delete_block,
    get_block_children,
    append_block_children,
)
from notion_cli.notion_api.types import Block


class TestGetBlock:
    """Tests for get_block function."""

    def test_get_block(self, sample_block_response):
        """Returns Block dataclass with raw preserved."""
        mock_client = MagicMock()
        mock_client.get.return_value = sample_block_response

        result = get_block(mock_client, "block-1234-5678-abcd-ef1234567890")

        # Verify correct API call
        mock_client.get.assert_called_once_with("blocks/block-1234-5678-abcd-ef1234567890")

        # Verify return type is Block dataclass
        assert isinstance(result, Block)
        assert result.id == "block-1234-5678-abcd-ef1234567890"
        assert result.type == "paragraph"
        assert result.has_children is False
        assert result.archived is False
        assert result.in_trash is False

        # Verify raw dict is preserved
        assert result.raw == sample_block_response
        assert result.raw["paragraph"]["rich_text"][0]["text"]["content"] == "Hello, world!"


class TestUpdateBlock:
    """Tests for update_block function."""

    def test_update_block(self):
        """PATCH with content and returns updated Block."""
        mock_client = MagicMock()
        updated_response = {
            "object": "block",
            "id": "block-123",
            "type": "paragraph",
            "parent": {"type": "page_id", "page_id": "page-456"},
            "has_children": False,
            "archived": False,
            "in_trash": False,
            "paragraph": {
                "rich_text": [
                    {"type": "text", "text": {"content": "Updated text"}}
                ],
                "color": "default"
            }
        }
        mock_client.patch.return_value = updated_response

        content = {
            "paragraph": {
                "rich_text": [{"type": "text", "text": {"content": "Updated text"}}]
            }
        }

        result = update_block(mock_client, "block-123", content)

        # Verify PATCH was called with correct args
        mock_client.patch.assert_called_once_with(
            "blocks/block-123",
            json_data=content
        )

        # Verify return type is Block
        assert isinstance(result, Block)
        assert result.id == "block-123"
        assert result.raw == updated_response


class TestDeleteBlock:
    """Tests for delete_block function."""

    def test_delete_block(self):
        """Returns archived Block (not None)."""
        mock_client = MagicMock()
        archived_response = {
            "object": "block",
            "id": "block-to-delete",
            "type": "paragraph",
            "parent": {"type": "page_id", "page_id": "page-456"},
            "has_children": False,
            "archived": True,  # Now archived
            "in_trash": True,  # In trash
            "paragraph": {
                "rich_text": [{"type": "text", "text": {"content": "Deleted content"}}],
                "color": "default"
            }
        }
        mock_client.delete.return_value = archived_response

        result = delete_block(mock_client, "block-to-delete")

        # Verify DELETE was called
        mock_client.delete.assert_called_once_with("blocks/block-to-delete")

        # CRITICAL: Returns Block, NOT None!
        assert result is not None
        assert isinstance(result, Block)
        assert result.id == "block-to-delete"
        assert result.archived is True
        assert result.in_trash is True
        assert result.raw == archived_response


class TestGetBlockChildren:
    """Tests for get_block_children function."""

    def test_children_pagination(self):
        """Iterates all children across multiple pages."""
        mock_client = MagicMock()

        # Page 1 response
        page1_response = {
            "results": [
                {
                    "object": "block",
                    "id": "child-1",
                    "type": "paragraph",
                    "parent": {"type": "block_id", "block_id": "parent-block"},
                    "has_children": False,
                    "archived": False,
                    "in_trash": False,
                },
                {
                    "object": "block",
                    "id": "child-2",
                    "type": "heading_1",
                    "parent": {"type": "block_id", "block_id": "parent-block"},
                    "has_children": False,
                    "archived": False,
                    "in_trash": False,
                },
            ],
            "has_more": True,
            "next_cursor": "cursor-abc",
        }

        # Page 2 response
        page2_response = {
            "results": [
                {
                    "object": "block",
                    "id": "child-3",
                    "type": "bulleted_list_item",
                    "parent": {"type": "block_id", "block_id": "parent-block"},
                    "has_children": False,
                    "archived": False,
                    "in_trash": False,
                },
            ],
            "has_more": False,
            "next_cursor": None,
        }

        # Mock client.get to return different responses based on params
        def mock_get(endpoint, params=None):
            if params and params.get("start_cursor") == "cursor-abc":
                return page2_response
            return page1_response

        mock_client.get.side_effect = mock_get

        # Collect all children
        children = list(get_block_children(mock_client, "parent-block"))

        # Verify all 3 children were returned
        assert len(children) == 3
        assert all(isinstance(c, Block) for c in children)
        assert [c.id for c in children] == ["child-1", "child-2", "child-3"]

        # Verify pagination calls were made
        assert mock_client.get.call_count == 2

    def test_children_recursive(self):
        """Fetches nested children when recursive=True."""
        mock_client = MagicMock()

        # Parent response with one child that has children
        parent_response = {
            "results": [
                {
                    "object": "block",
                    "id": "child-with-children",
                    "type": "toggle",
                    "parent": {"type": "block_id", "block_id": "parent-block"},
                    "has_children": True,  # Has nested children!
                    "archived": False,
                    "in_trash": False,
                },
                {
                    "object": "block",
                    "id": "child-without-children",
                    "type": "paragraph",
                    "parent": {"type": "block_id", "block_id": "parent-block"},
                    "has_children": False,
                    "archived": False,
                    "in_trash": False,
                },
            ],
            "has_more": False,
            "next_cursor": None,
        }

        # Nested children response
        nested_response = {
            "results": [
                {
                    "object": "block",
                    "id": "nested-child-1",
                    "type": "paragraph",
                    "parent": {"type": "block_id", "block_id": "child-with-children"},
                    "has_children": False,
                    "archived": False,
                    "in_trash": False,
                },
                {
                    "object": "block",
                    "id": "nested-child-2",
                    "type": "paragraph",
                    "parent": {"type": "block_id", "block_id": "child-with-children"},
                    "has_children": False,
                    "archived": False,
                    "in_trash": False,
                },
            ],
            "has_more": False,
            "next_cursor": None,
        }

        def mock_get(endpoint, params=None):
            if "child-with-children" in endpoint:
                return nested_response
            return parent_response

        mock_client.get.side_effect = mock_get

        # Collect all children recursively
        children = list(get_block_children(mock_client, "parent-block", recursive=True))

        # Should have 4 blocks: 2 at top level + 2 nested
        assert len(children) == 4
        ids = [c.id for c in children]
        # Order: child-with-children, then its nested children, then child-without-children
        assert ids == [
            "child-with-children",
            "nested-child-1",
            "nested-child-2",
            "child-without-children",
        ]


class TestAppendBlockChildren:
    """Tests for append_block_children function."""

    def test_append_is_patch(self):
        """Uses PATCH method (not POST!)."""
        mock_client = MagicMock()
        mock_client.patch.return_value = {
            "results": [
                {
                    "object": "block",
                    "id": "new-block-1",
                    "type": "paragraph",
                    "parent": {"type": "page_id", "page_id": "page-123"},
                    "has_children": False,
                    "archived": False,
                    "in_trash": False,
                }
            ]
        }

        children = [
            {"type": "paragraph", "paragraph": {"rich_text": [{"type": "text", "text": {"content": "Hello"}}]}}
        ]

        result = append_block_children(mock_client, "page-123", children)

        # CRITICAL: Must use PATCH, not POST!
        mock_client.patch.assert_called_once()
        mock_client.post.assert_not_called()

        # Verify endpoint
        call_args = mock_client.patch.call_args
        assert call_args[0][0] == "blocks/page-123/children"
        assert call_args[1]["json_data"]["children"] == children

        # Verify returns list of Blocks
        assert len(result) == 1
        assert isinstance(result[0], Block)
        assert result[0].id == "new-block-1"

    def test_append_with_after(self):
        """After parameter included in request body."""
        mock_client = MagicMock()
        mock_client.patch.return_value = {
            "results": [
                {
                    "object": "block",
                    "id": "new-block-1",
                    "type": "paragraph",
                    "parent": {"type": "page_id", "page_id": "page-123"},
                    "has_children": False,
                    "archived": False,
                    "in_trash": False,
                }
            ]
        }

        children = [
            {"type": "paragraph", "paragraph": {"rich_text": [{"type": "text", "text": {"content": "After block"}}]}}
        ]

        result = append_block_children(
            mock_client,
            "page-123",
            children,
            after="existing-block-id"
        )

        # Verify 'after' parameter was included
        call_args = mock_client.patch.call_args
        json_data = call_args[1]["json_data"]
        assert json_data["after"] == "existing-block-id"
        assert json_data["children"] == children

    def test_append_chunks_at_100(self):
        """Splits large lists into chunks of 100."""
        mock_client = MagicMock()

        # Generate 250 children (should be 3 chunks: 100, 100, 50)
        children = [
            {"type": "paragraph", "paragraph": {"rich_text": [{"type": "text", "text": {"content": f"Block {i}"}}]}}
            for i in range(250)
        ]

        # Mock responses for each chunk
        def create_response(start, count):
            return {
                "results": [
                    {
                        "object": "block",
                        "id": f"created-block-{start + i}",
                        "type": "paragraph",
                        "parent": {"type": "page_id", "page_id": "page-123"},
                        "has_children": False,
                        "archived": False,
                        "in_trash": False,
                    }
                    for i in range(count)
                ]
            }

        mock_client.patch.side_effect = [
            create_response(0, 100),    # First chunk
            create_response(100, 100),  # Second chunk
            create_response(200, 50),   # Third chunk
        ]

        result = append_block_children(mock_client, "page-123", children)

        # Verify 3 PATCH calls were made
        assert mock_client.patch.call_count == 3

        # Verify chunk sizes
        calls = mock_client.patch.call_args_list

        # First chunk: 100 children
        first_chunk = calls[0][1]["json_data"]["children"]
        assert len(first_chunk) == 100

        # Second chunk: 100 children
        second_chunk = calls[1][1]["json_data"]["children"]
        assert len(second_chunk) == 100

        # Third chunk: 50 children
        third_chunk = calls[2][1]["json_data"]["children"]
        assert len(third_chunk) == 50

        # Verify all 250 blocks were returned
        assert len(result) == 250
        assert all(isinstance(b, Block) for b in result)

    def test_append_chunks_uses_last_block_id_as_after(self):
        """Subsequent chunks use last block ID from previous chunk as 'after'."""
        mock_client = MagicMock()

        # Generate 150 children (2 chunks)
        children = [
            {"type": "paragraph", "paragraph": {"rich_text": [{"type": "text", "text": {"content": f"Block {i}"}}]}}
            for i in range(150)
        ]

        # First chunk response - last block ID will be "last-of-chunk-1"
        first_response = {
            "results": [
                {
                    "object": "block",
                    "id": f"block-{i}",
                    "type": "paragraph",
                    "parent": {"type": "page_id", "page_id": "page-123"},
                    "has_children": False,
                    "archived": False,
                    "in_trash": False,
                }
                for i in range(99)
            ] + [
                {
                    "object": "block",
                    "id": "last-of-chunk-1",  # This should be used as 'after' for next chunk
                    "type": "paragraph",
                    "parent": {"type": "page_id", "page_id": "page-123"},
                    "has_children": False,
                    "archived": False,
                    "in_trash": False,
                }
            ]
        }

        second_response = {
            "results": [
                {
                    "object": "block",
                    "id": f"block-{100 + i}",
                    "type": "paragraph",
                    "parent": {"type": "page_id", "page_id": "page-123"},
                    "has_children": False,
                    "archived": False,
                    "in_trash": False,
                }
                for i in range(50)
            ]
        }

        mock_client.patch.side_effect = [first_response, second_response]

        # Call with initial 'after' parameter
        result = append_block_children(mock_client, "page-123", children, after="initial-after-id")

        calls = mock_client.patch.call_args_list

        # First chunk should use the initial 'after' value
        first_call_data = calls[0][1]["json_data"]
        assert first_call_data.get("after") == "initial-after-id"

        # Second chunk should use the last block ID from first chunk
        second_call_data = calls[1][1]["json_data"]
        assert second_call_data.get("after") == "last-of-chunk-1"

    def test_append_empty_children_list(self):
        """Handles empty children list gracefully."""
        mock_client = MagicMock()

        result = append_block_children(mock_client, "page-123", [])

        # No API calls should be made for empty list
        mock_client.patch.assert_not_called()

        # Empty result
        assert result == []
