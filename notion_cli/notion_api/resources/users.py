"""
Notion Users API resource module.

Provides functions for listing and retrieving Notion workspace users.

Note: User info capability must be enabled in the integration settings
(Notion workspace settings) for these endpoints to work. Otherwise,
the API returns a 403 Forbidden error.
"""

from typing import Iterator

from notion_cli.notion_api.client import NotionClient, paginate
from notion_cli.notion_api.types import User


def list_users(
    client: NotionClient,
    page_size: int = 100,
) -> Iterator[User]:
    """
    List all users in the workspace.

    Iterates through all users (people and bots) that the integration
    has access to. Results are paginated automatically.

    Args:
        client: NotionClient instance for making API requests.
        page_size: Number of users to fetch per page (max 100).

    Yields:
        User objects for each user in the workspace.

    Raises:
        PermissionError: If User info capability is not enabled for the integration.
        AuthenticationError: If the API key is invalid.
        RateLimitError: If rate limits are exceeded after retries.

    Example:
        client = NotionClient()
        for user in list_users(client):
            print(f"{user.name} ({user.type})")
    """
    def get_page(cursor: str | None) -> dict:
        params = {"page_size": page_size}
        if cursor:
            params["start_cursor"] = cursor
        return client.get("users", params=params)

    for item in paginate(get_page):
        yield User.from_api(item)


def get_user(client: NotionClient, user_id: str) -> User:
    """
    Retrieve a user by ID.

    Args:
        client: NotionClient instance for making API requests.
        user_id: The UUID of the user to retrieve.

    Returns:
        User object with the user's information.

    Raises:
        NotFoundError: If the user does not exist.
        PermissionError: If User info capability is not enabled for the integration.
        AuthenticationError: If the API key is invalid.

    Example:
        client = NotionClient()
        user = get_user(client, "12345678-1234-1234-1234-123456789abc")
        print(f"{user.name}: {user.type}")
    """
    response = client.get(f"users/{user_id}")
    return User.from_api(response)


def get_me(client: NotionClient) -> User:
    """
    Get the bot user for the current integration.

    Returns information about the bot user associated with the
    API token being used. This is useful for identifying the
    integration itself.

    Args:
        client: NotionClient instance for making API requests.

    Returns:
        User object representing the bot user for this integration.

    Raises:
        AuthenticationError: If the API key is invalid.

    Example:
        client = NotionClient()
        bot = get_me(client)
        print(f"Bot name: {bot.name}")
        print(f"Bot ID: {bot.id}")
    """
    response = client.get("users/me")
    return User.from_api(response)
