"""
Tests for Comments API resource module.
"""

import pytest
from unittest.mock import MagicMock, patch

from notion_cli.notion_api.client import NotionClient
from notion_cli.notion_api.resources.comments import create_comment, list_comments
from notion_cli.notion_api.types import Comment


class TestCreateComment:
    """Tests for create_comment function."""

    def test_create_comment_on_page(self, mock_env_api_key, sample_comment_response):
        """Creates comment with page_id in parent."""
        client = NotionClient()
        page_id = "12345678-1234-1234-1234-123456789abc"

        mock_response = MagicMock()
        mock_response.status_code = 200
        mock_response.json.return_value = sample_comment_response

        with patch("notion_cli.notion_api.client._HTTP_CLIENT.request") as mock_request:
            with patch("notion_cli.notion_api.client.time.monotonic", return_value=0.0):
                mock_request.return_value = mock_response

                comment = create_comment(
                    client,
                    text="Test comment on page",
                    page_id=page_id
                )

                # Verify comment was created
                assert isinstance(comment, Comment)
                assert comment.id == sample_comment_response["id"]
                assert comment.discussion_id == sample_comment_response["discussion_id"]

                # Verify API call had correct structure
                mock_request.assert_called_once()
                call_kwargs = mock_request.call_args.kwargs
                assert call_kwargs["method"] == "POST"
                assert "comments" in call_kwargs["url"]

                # Verify request body structure
                request_body = call_kwargs["json"]
                assert "parent" in request_body
                assert request_body["parent"] == {"page_id": page_id}
                assert "rich_text" in request_body
                assert request_body["rich_text"][0]["text"]["content"] == "Test comment on page"

    def test_create_comment_on_block(self, mock_env_api_key, sample_comment_response):
        """Creates comment with block_id in parent (API limitation: replies to existing discussion)."""
        client = NotionClient()
        block_id = "block-1234-5678-abcd-ef1234567890"

        # Modify sample response to have block as parent
        block_comment_response = sample_comment_response.copy()
        block_comment_response["parent"] = {
            "type": "block_id",
            "block_id": block_id
        }

        mock_response = MagicMock()
        mock_response.status_code = 200
        mock_response.json.return_value = block_comment_response

        with patch("notion_cli.notion_api.client._HTTP_CLIENT.request") as mock_request:
            with patch("notion_cli.notion_api.client.time.monotonic", return_value=0.0):
                mock_request.return_value = mock_response

                comment = create_comment(
                    client,
                    text="Test comment on block",
                    block_id=block_id
                )

                # Verify comment was created
                assert isinstance(comment, Comment)

                # Verify API call had correct structure
                call_kwargs = mock_request.call_args.kwargs
                request_body = call_kwargs["json"]
                assert request_body["parent"] == {"block_id": block_id}

    def test_reply_to_discussion(self, mock_env_api_key, sample_comment_response):
        """Creates reply using discussion_id."""
        client = NotionClient()
        discussion_id = "discussion-abcd-1234-5678-ef1234567890"

        mock_response = MagicMock()
        mock_response.status_code = 200
        mock_response.json.return_value = sample_comment_response

        with patch("notion_cli.notion_api.client._HTTP_CLIENT.request") as mock_request:
            with patch("notion_cli.notion_api.client.time.monotonic", return_value=0.0):
                mock_request.return_value = mock_response

                comment = create_comment(
                    client,
                    text="This is a reply",
                    discussion_id=discussion_id
                )

                # Verify comment was created
                assert isinstance(comment, Comment)

                # Verify API call used discussion_id
                call_kwargs = mock_request.call_args.kwargs
                request_body = call_kwargs["json"]
                assert "discussion_id" in request_body
                assert request_body["discussion_id"] == discussion_id
                assert "parent" not in request_body  # Should not have parent when using discussion_id

    def test_create_requires_target(self, mock_env_api_key):
        """Raises ValueError if no target (page_id, block_id, or discussion_id) provided."""
        client = NotionClient()

        with pytest.raises(ValueError) as exc_info:
            create_comment(client, text="Orphan comment")

        assert "Must provide page_id, block_id, or discussion_id" in str(exc_info.value)

    def test_discussion_id_takes_precedence(self, mock_env_api_key, sample_comment_response):
        """When discussion_id is provided, it takes precedence over page_id/block_id."""
        client = NotionClient()
        discussion_id = "discussion-abcd-1234-5678-ef1234567890"
        page_id = "12345678-1234-1234-1234-123456789abc"

        mock_response = MagicMock()
        mock_response.status_code = 200
        mock_response.json.return_value = sample_comment_response

        with patch("notion_cli.notion_api.client._HTTP_CLIENT.request") as mock_request:
            with patch("notion_cli.notion_api.client.time.monotonic", return_value=0.0):
                mock_request.return_value = mock_response

                # Provide both discussion_id and page_id
                comment = create_comment(
                    client,
                    text="Reply with both params",
                    page_id=page_id,
                    discussion_id=discussion_id
                )

                # Verify discussion_id was used, not page_id
                call_kwargs = mock_request.call_args.kwargs
                request_body = call_kwargs["json"]
                assert "discussion_id" in request_body
                assert "parent" not in request_body


class TestListComments:
    """Tests for list_comments function."""

    def test_list_comments(self, mock_env_api_key, sample_comment_response):
        """Pagination works correctly for listing comments."""
        client = NotionClient()
        block_id = "12345678-1234-1234-1234-123456789abc"

        # Create two pages of results
        comment1 = sample_comment_response.copy()
        comment1["id"] = "comment-1"
        comment2 = sample_comment_response.copy()
        comment2["id"] = "comment-2"
        comment3 = sample_comment_response.copy()
        comment3["id"] = "comment-3"

        page1_response = MagicMock()
        page1_response.status_code = 200
        page1_response.json.return_value = {
            "object": "list",
            "results": [comment1, comment2],
            "has_more": True,
            "next_cursor": "cursor-abc123",
        }

        page2_response = MagicMock()
        page2_response.status_code = 200
        page2_response.json.return_value = {
            "object": "list",
            "results": [comment3],
            "has_more": False,
            "next_cursor": None,
        }

        with patch("notion_cli.notion_api.client._HTTP_CLIENT.request") as mock_request:
            with patch("notion_cli.notion_api.client.time.monotonic", return_value=0.0):
                mock_request.side_effect = [page1_response, page2_response]

                comments = list(list_comments(client, block_id))

                # Verify all comments were returned
                assert len(comments) == 3
                assert all(isinstance(c, Comment) for c in comments)
                assert comments[0].id == "comment-1"
                assert comments[1].id == "comment-2"
                assert comments[2].id == "comment-3"

                # Verify pagination was used
                assert mock_request.call_count == 2

                # Verify first call parameters
                first_call = mock_request.call_args_list[0]
                first_params = first_call.kwargs.get("params", {})
                assert first_params.get("block_id") == block_id

                # Verify second call included cursor
                second_call = mock_request.call_args_list[1]
                second_params = second_call.kwargs.get("params", {})
                assert second_params.get("start_cursor") == "cursor-abc123"

    def test_list_comments_on_page(self, mock_env_api_key, sample_comment_response):
        """Pages are blocks, so passing page_id works for listing comments."""
        client = NotionClient()
        page_id = "12345678-1234-1234-1234-123456789abc"  # This is a page ID

        mock_response = MagicMock()
        mock_response.status_code = 200
        mock_response.json.return_value = {
            "object": "list",
            "results": [sample_comment_response],
            "has_more": False,
            "next_cursor": None,
        }

        with patch("notion_cli.notion_api.client._HTTP_CLIENT.request") as mock_request:
            with patch("notion_cli.notion_api.client.time.monotonic", return_value=0.0):
                mock_request.return_value = mock_response

                # Use page_id as block_id (pages are blocks)
                comments = list(list_comments(client, page_id))

                # Verify comment was returned
                assert len(comments) == 1
                assert comments[0].id == sample_comment_response["id"]

                # Verify API was called with page_id as block_id
                call_kwargs = mock_request.call_args.kwargs
                assert call_kwargs["params"]["block_id"] == page_id

    def test_list_comments_empty(self, mock_env_api_key):
        """Handles empty results gracefully."""
        client = NotionClient()
        block_id = "12345678-1234-1234-1234-123456789abc"

        mock_response = MagicMock()
        mock_response.status_code = 200
        mock_response.json.return_value = {
            "object": "list",
            "results": [],
            "has_more": False,
            "next_cursor": None,
        }

        with patch("notion_cli.notion_api.client._HTTP_CLIENT.request") as mock_request:
            with patch("notion_cli.notion_api.client.time.monotonic", return_value=0.0):
                mock_request.return_value = mock_response

                comments = list(list_comments(client, block_id))

                assert comments == []

    def test_list_comments_page_size(self, mock_env_api_key, sample_comment_response):
        """Custom page_size is passed to API."""
        client = NotionClient()
        block_id = "12345678-1234-1234-1234-123456789abc"
        custom_page_size = 50

        mock_response = MagicMock()
        mock_response.status_code = 200
        mock_response.json.return_value = {
            "object": "list",
            "results": [sample_comment_response],
            "has_more": False,
            "next_cursor": None,
        }

        with patch("notion_cli.notion_api.client._HTTP_CLIENT.request") as mock_request:
            with patch("notion_cli.notion_api.client.time.monotonic", return_value=0.0):
                mock_request.return_value = mock_response

                list(list_comments(client, block_id, page_size=custom_page_size))

                # Verify page_size was passed
                call_kwargs = mock_request.call_args.kwargs
                assert call_kwargs["params"]["page_size"] == custom_page_size
