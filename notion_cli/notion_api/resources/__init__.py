"""
Notion API resource modules.

Each module provides functions for interacting with a specific
Notion API resource type.
"""

from notion_cli.notion_api.resources.pages import (
    create_page,
    get_page,
    update_page,
    archive_page,
)
from notion_cli.notion_api.resources.databases import (
    create_database,
    get_database,
    update_database,
    query_database,
)
from notion_cli.notion_api.resources.blocks import (
    get_block,
    update_block,
    delete_block,
    get_block_children,
    append_block_children,
)
from notion_cli.notion_api.resources.users import (
    list_users,
    get_user,
    get_me,
)
from notion_cli.notion_api.resources.search import search
from notion_cli.notion_api.resources.comments import (
    create_comment,
    list_comments,
)
from notion_cli.notion_api.resources.projects import (
    create_project_database,
    add_ticket,
    import_tickets,
    update_ticket_status,
    get_project_progress,
    list_tickets,
    TicketData,
    ProjectProgress,
    AGENT_PROFILES,
    SIZES,
    STATUSES,
)

__all__ = [
    # Pages
    "create_page",
    "get_page",
    "update_page",
    "archive_page",
    # Databases
    "create_database",
    "get_database",
    "update_database",
    "query_database",
    # Blocks
    "get_block",
    "update_block",
    "delete_block",
    "get_block_children",
    "append_block_children",
    # Users
    "list_users",
    "get_user",
    "get_me",
    # Search
    "search",
    # Comments
    "create_comment",
    "list_comments",
    # Projects
    "create_project_database",
    "add_ticket",
    "import_tickets",
    "update_ticket_status",
    "get_project_progress",
    "list_tickets",
    "TicketData",
    "ProjectProgress",
    "AGENT_PROFILES",
    "SIZES",
    "STATUSES",
]
