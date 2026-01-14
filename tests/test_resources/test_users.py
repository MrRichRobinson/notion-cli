"""
Tests for Users resource module.
"""

import pytest
from unittest.mock import MagicMock, patch

from notion_cli.notion_api.resources.users import (
    list_users,
    get_user,
    get_me,
)
from notion_cli.notion_api.types import User


class TestListUsers:
    """Tests for list_users function."""

    def test_list_users(self, mock_env_api_key, sample_user_response):
        """Returns User dataclasses with raw preserved."""
        from notion_cli.notion_api.client import NotionClient

        client = NotionClient()

        mock_response = MagicMock()
        mock_response.status_code = 200
        mock_response.json.return_value = {
            "object": "list",
            "results": [sample_user_response],
            "has_more": False,
            "next_cursor": None,
        }

        with patch("notion_cli.notion_api.client._HTTP_CLIENT.request") as mock_request:
            with patch("notion_cli.notion_api.client.time.monotonic", return_value=0.0):
                mock_request.return_value = mock_response

                users = list(list_users(client))

                # Verify we got a list of User objects
                assert len(users) == 1
                assert isinstance(users[0], User)

                # Verify User fields
                assert users[0].id == sample_user_response["id"]
                assert users[0].name == sample_user_response["name"]
                assert users[0].type == sample_user_response["type"]
                assert users[0].avatar_url == sample_user_response["avatar_url"]

                # Verify raw is preserved
                assert users[0].raw == sample_user_response
                assert users[0].raw["person"]["email"] == "test@example.com"

                # Verify correct endpoint was called
                call_kwargs = mock_request.call_args
                assert "users" in call_kwargs.kwargs["url"]
                assert call_kwargs.kwargs["method"] == "GET"

    def test_list_users_pagination(self, mock_env_api_key):
        """Pagination works correctly."""
        from notion_cli.notion_api.client import NotionClient

        client = NotionClient()

        user1 = {
            "object": "user",
            "id": "user-1111-1111-1111-111111111111",
            "type": "person",
            "name": "User One",
            "avatar_url": None,
        }
        user2 = {
            "object": "user",
            "id": "user-2222-2222-2222-222222222222",
            "type": "person",
            "name": "User Two",
            "avatar_url": None,
        }
        user3 = {
            "object": "user",
            "id": "user-3333-3333-3333-333333333333",
            "type": "bot",
            "name": "Bot User",
            "avatar_url": None,
        }

        mock_response_page1 = MagicMock()
        mock_response_page1.status_code = 200
        mock_response_page1.json.return_value = {
            "object": "list",
            "results": [user1, user2],
            "has_more": True,
            "next_cursor": "cursor-abc123",
        }

        mock_response_page2 = MagicMock()
        mock_response_page2.status_code = 200
        mock_response_page2.json.return_value = {
            "object": "list",
            "results": [user3],
            "has_more": False,
            "next_cursor": None,
        }

        with patch("notion_cli.notion_api.client._HTTP_CLIENT.request") as mock_request:
            with patch("notion_cli.notion_api.client.time.monotonic", return_value=0.0):
                mock_request.side_effect = [mock_response_page1, mock_response_page2]

                users = list(list_users(client, page_size=2))

                # Verify all users from both pages are returned
                assert len(users) == 3
                assert users[0].id == "user-1111-1111-1111-111111111111"
                assert users[1].id == "user-2222-2222-2222-222222222222"
                assert users[2].id == "user-3333-3333-3333-333333333333"

                # Verify two requests were made
                assert mock_request.call_count == 2

                # Verify second request includes cursor
                second_call = mock_request.call_args_list[1]
                assert second_call.kwargs["params"]["start_cursor"] == "cursor-abc123"


class TestGetUser:
    """Tests for get_user function."""

    def test_get_user(self, mock_env_api_key, sample_user_response):
        """Correct endpoint called and User returned."""
        from notion_cli.notion_api.client import NotionClient

        client = NotionClient()
        user_id = sample_user_response["id"]

        mock_response = MagicMock()
        mock_response.status_code = 200
        mock_response.json.return_value = sample_user_response

        with patch("notion_cli.notion_api.client._HTTP_CLIENT.request") as mock_request:
            with patch("notion_cli.notion_api.client.time.monotonic", return_value=0.0):
                mock_request.return_value = mock_response

                user = get_user(client, user_id)

                # Verify User object returned
                assert isinstance(user, User)
                assert user.id == user_id
                assert user.name == "Test User"
                assert user.type == "person"

                # Verify raw preserved
                assert user.raw == sample_user_response

                # Verify correct endpoint called
                call_kwargs = mock_request.call_args
                assert f"users/{user_id}" in call_kwargs.kwargs["url"]
                assert call_kwargs.kwargs["method"] == "GET"


class TestGetMe:
    """Tests for get_me function."""

    def test_me(self, mock_env_api_key):
        """Calls /users/me endpoint and returns bot User."""
        from notion_cli.notion_api.client import NotionClient

        client = NotionClient()

        bot_response = {
            "object": "user",
            "id": "bot-1234-5678-abcd-ef1234567890",
            "type": "bot",
            "name": "My Integration Bot",
            "avatar_url": "https://example.com/bot-avatar.png",
            "bot": {
                "owner": {
                    "type": "workspace",
                    "workspace": True,
                },
                "workspace_name": "Test Workspace",
            },
        }

        mock_response = MagicMock()
        mock_response.status_code = 200
        mock_response.json.return_value = bot_response

        with patch("notion_cli.notion_api.client._HTTP_CLIENT.request") as mock_request:
            with patch("notion_cli.notion_api.client.time.monotonic", return_value=0.0):
                mock_request.return_value = mock_response

                bot = get_me(client)

                # Verify User object returned
                assert isinstance(bot, User)
                assert bot.id == "bot-1234-5678-abcd-ef1234567890"
                assert bot.name == "My Integration Bot"
                assert bot.type == "bot"

                # Verify raw preserved with bot-specific fields
                assert bot.raw == bot_response
                assert bot.raw["bot"]["workspace_name"] == "Test Workspace"

                # Verify /users/me endpoint called
                call_kwargs = mock_request.call_args
                assert "users/me" in call_kwargs.kwargs["url"]
                assert call_kwargs.kwargs["method"] == "GET"
