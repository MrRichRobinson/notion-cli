"""
Notion CLI Project Workflow resource module.

Provides functions for managing project task databases with standardized
schemas for the Planning Agent workflow:
- Create project databases with predefined schema
- Add and import tickets with auto-generated IDs
- Update ticket status and review notes
- Track project progress

All ticket IDs are auto-generated in the format PROJ-001, PROJ-002, etc.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Iterator, Optional

from notion_cli.notion_api.client import NotionClient
from notion_cli.notion_api.resources.databases import (
    create_database,
    get_database,
    query_database,
)
from notion_cli.notion_api.resources.pages import create_page, update_page
from notion_cli.notion_api.types import Database, Page


# Fixed set of agent profiles for consistency
AGENT_PROFILES = [
    "Backend",
    "Frontend",
    "DevOps",
    "Reviewer",
    "Full-Stack",
    "Architect",
    "QA",
]

# Fixed set of T-shirt sizes
SIZES = ["XS", "S", "M", "L", "XL"]

# Status values for the workflow
STATUSES = ["Todo", "In Progress", "In Review", "Done", "Blocked"]


def get_project_schema() -> dict:
    """Return the standard project database schema.

    This schema matches the Planning Agent ticket format with properties for:
    - Title (title): Primary field
    - Ticket ID (rich_text): Auto-generated PROJ-001, etc.
    - Description (rich_text): What is being built
    - Acceptance Criteria (rich_text): How success is verified
    - Validation Approach (rich_text): Tests, checks, assertions
    - Dependencies (rich_text): Ticket IDs or "None"
    - Size (select): XS, S, M, L, XL
    - Agent Profile (select): Backend, Frontend, DevOps, etc.
    - Status (status): Todo, In Progress, In Review, Done, Blocked
    - Review Notes (rich_text): Reviewer feedback
    """
    return {
        "properties": {
            "Title": {"title": {}},
            "Ticket ID": {"rich_text": {}},
            "Description": {"rich_text": {}},
            "Acceptance Criteria": {"rich_text": {}},
            "Validation Approach": {"rich_text": {}},
            "Dependencies": {"rich_text": {}},
            "Size": {
                "select": {
                    "options": [
                        {"name": "XS", "color": "gray"},
                        {"name": "S", "color": "blue"},
                        {"name": "M", "color": "green"},
                        {"name": "L", "color": "yellow"},
                        {"name": "XL", "color": "red"},
                    ]
                }
            },
            "Agent Profile": {
                "select": {
                    "options": [
                        {"name": "Backend", "color": "blue"},
                        {"name": "Frontend", "color": "purple"},
                        {"name": "DevOps", "color": "orange"},
                        {"name": "Reviewer", "color": "pink"},
                        {"name": "Full-Stack", "color": "green"},
                        {"name": "Architect", "color": "red"},
                        {"name": "QA", "color": "yellow"},
                    ]
                }
            },
            "Status": {
                "status": {
                    "options": [
                        {"name": "Todo", "color": "default"},
                        {"name": "In Progress", "color": "blue"},
                        {"name": "In Review", "color": "yellow"},
                        {"name": "Done", "color": "green"},
                        {"name": "Blocked", "color": "red"},
                    ],
                    "groups": [
                        {"name": "To-do", "option_ids": []},
                        {"name": "In progress", "option_ids": []},
                        {"name": "Complete", "option_ids": []},
                    ],
                }
            },
            "Review Notes": {"rich_text": {}},
        }
    }


def _extract_ticket_number(ticket_id: str) -> int:
    """Extract the numeric part from a ticket ID like PROJ-042."""
    match = re.search(r"PROJ-(\d+)", ticket_id)
    if match:
        return int(match.group(1))
    return 0


def _get_next_ticket_id(client: NotionClient, database_id: str) -> str:
    """Determine the next ticket ID by querying existing tickets.

    Queries all tickets, finds the highest PROJ-XXX number, and returns
    the next sequential ID formatted as PROJ-001, PROJ-002, etc.
    """
    max_num = 0

    for page in query_database(client, database_id):
        ticket_id_prop = page.properties.get("Ticket ID", {})
        if ticket_id_prop.get("type") == "rich_text":
            rich_text = ticket_id_prop.get("rich_text", [])
            if rich_text:
                text = rich_text[0].get("plain_text", "")
                num = _extract_ticket_number(text)
                if num > max_num:
                    max_num = num

    next_num = max_num + 1
    return f"PROJ-{next_num:03d}"


def _build_rich_text(content: str) -> list[dict]:
    """Build a rich_text array from plain text."""
    if not content:
        return []
    return [{"type": "text", "text": {"content": content}}]


@dataclass
class TicketData:
    """Data structure for creating a ticket."""

    title: str
    description: str = ""
    acceptance_criteria: str = ""
    validation_approach: str = ""
    dependencies: str = ""
    size: str = "M"
    agent_profile: str = "Full-Stack"
    status: str = "Todo"
    review_notes: str = ""


def create_project_database(
    client: NotionClient,
    parent_id: str,
    title: str,
) -> Database:
    """Create a new project task database with the standard schema.

    Args:
        client: NotionClient instance for API calls.
        parent_id: ID of the parent page.
        title: Title for the project database.

    Returns:
        Database instance with the created database.

    Example:
        db = create_project_database(client, parent_page_id, "Auth System")
        print(f"Created database: {db.id}")
    """
    schema = get_project_schema()
    return create_database(client, parent_id, title, schema)


def add_ticket(
    client: NotionClient,
    database_id: str,
    ticket: TicketData,
    ticket_id: Optional[str] = None,
) -> Page:
    """Add a single ticket to a project database.

    If ticket_id is not provided, automatically generates the next
    sequential ID (PROJ-001, PROJ-002, etc.).

    Args:
        client: NotionClient instance for API calls.
        database_id: ID of the project database.
        ticket: TicketData with ticket details.
        ticket_id: Optional explicit ticket ID (auto-generated if not provided).

    Returns:
        Page instance for the created ticket.

    Example:
        ticket = TicketData(
            title="Implement auth middleware",
            description="Add JWT validation",
            size="M",
            agent_profile="Backend",
        )
        page = add_ticket(client, db_id, ticket)
        print(f"Created: {page.id}")
    """
    if ticket_id is None:
        ticket_id = _get_next_ticket_id(client, database_id)

    # Format dependencies as comma-separated string
    deps = ticket.dependencies if ticket.dependencies else ""

    properties = {
        "Title": {"title": _build_rich_text(ticket.title)},
        "Ticket ID": {"rich_text": _build_rich_text(ticket_id)},
        "Description": {"rich_text": _build_rich_text(ticket.description)},
        "Acceptance Criteria": {"rich_text": _build_rich_text(ticket.acceptance_criteria)},
        "Validation Approach": {"rich_text": _build_rich_text(ticket.validation_approach)},
        "Dependencies": {"rich_text": _build_rich_text(deps)},
        "Size": {"select": {"name": ticket.size}},
        "Agent Profile": {"select": {"name": ticket.agent_profile}},
        "Status": {"status": {"name": ticket.status}},
        "Review Notes": {"rich_text": _build_rich_text(ticket.review_notes)},
    }

    return create_page(client, database_id, "database_id", properties)


def import_tickets(
    client: NotionClient,
    database_id: str,
    tickets: list[dict],
) -> list[Page]:
    """Bulk import tickets from a list of dictionaries.

    Ticket IDs are auto-generated sequentially starting from the next
    available number.

    Args:
        client: NotionClient instance for API calls.
        database_id: ID of the project database.
        tickets: List of ticket dictionaries with keys:
            - title (required)
            - description (optional)
            - acceptance_criteria (optional)
            - validation_approach (optional)
            - dependencies (optional, list of strings)
            - size (optional, default "M")
            - agent_profile (optional, default "Full-Stack")

    Returns:
        List of Page instances for created tickets.

    Example:
        tickets = [
            {"title": "Task 1", "size": "S", "agent_profile": "Backend"},
            {"title": "Task 2", "size": "M", "dependencies": ["PROJ-001"]},
        ]
        pages = import_tickets(client, db_id, tickets)
    """
    # Get the starting ticket number
    next_id = _get_next_ticket_id(client, database_id)
    next_num = _extract_ticket_number(next_id)
    if next_num == 0:
        next_num = 1

    results = []
    for ticket_dict in tickets:
        ticket_id = f"PROJ-{next_num:03d}"
        next_num += 1

        # Handle dependencies - convert list to comma-separated string
        deps = ticket_dict.get("dependencies", [])
        if isinstance(deps, list):
            deps = ", ".join(deps)

        ticket = TicketData(
            title=ticket_dict.get("title", "Untitled"),
            description=ticket_dict.get("description", ""),
            acceptance_criteria=ticket_dict.get("acceptance_criteria", ""),
            validation_approach=ticket_dict.get("validation_approach", ""),
            dependencies=deps,
            size=ticket_dict.get("size", "M"),
            agent_profile=ticket_dict.get("agent_profile", "Full-Stack"),
            status="Todo",
        )

        page = add_ticket(client, database_id, ticket, ticket_id=ticket_id)
        results.append(page)

    return results


def update_ticket_status(
    client: NotionClient,
    page_id: str,
    status: str,
    review_notes: Optional[str] = None,
) -> Page:
    """Update a ticket's status and optionally add review notes.

    Args:
        client: NotionClient instance for API calls.
        page_id: ID of the ticket (page) to update.
        status: New status value (Todo, In Progress, In Review, Done, Blocked).
        review_notes: Optional review notes to add/update.

    Returns:
        Updated Page instance.

    Raises:
        ValueError: If status is not a valid status value.

    Example:
        # Move to review
        update_ticket_status(client, page_id, "In Review")

        # Mark as done with notes
        update_ticket_status(client, page_id, "Done", review_notes="LGTM")
    """
    if status not in STATUSES:
        raise ValueError(f"Invalid status '{status}'. Must be one of: {STATUSES}")

    properties: dict = {
        "Status": {"status": {"name": status}},
    }

    if review_notes is not None:
        properties["Review Notes"] = {"rich_text": _build_rich_text(review_notes)}

    return update_page(client, page_id, properties)


@dataclass
class ProjectProgress:
    """Progress summary for a project database."""

    database_id: str
    database_title: str
    total: int
    by_status: dict[str, int]
    tickets_by_status: dict[str, list[dict]]


def get_project_progress(
    client: NotionClient,
    database_id: str,
) -> ProjectProgress:
    """Get progress summary for a project database.

    Queries all tickets and aggregates counts by status, plus lists
    tickets currently in progress or in review.

    Args:
        client: NotionClient instance for API calls.
        database_id: ID of the project database.

    Returns:
        ProjectProgress with counts and ticket lists.

    Example:
        progress = get_project_progress(client, db_id)
        print(f"Total: {progress.total}")
        print(f"Done: {progress.by_status.get('Done', 0)}")
    """
    db = get_database(client, database_id)
    title = db.title or "Untitled Project"

    by_status: dict[str, int] = {s: 0 for s in STATUSES}
    tickets_by_status: dict[str, list[dict]] = {s: [] for s in STATUSES}
    total = 0

    for page in query_database(client, database_id):
        total += 1

        # Extract status
        status_prop = page.properties.get("Status", {})
        status_obj = status_prop.get("status", {})
        status_name = status_obj.get("name", "Todo") if status_obj else "Todo"

        if status_name in by_status:
            by_status[status_name] += 1
        else:
            by_status["Todo"] += 1
            status_name = "Todo"

        # Extract ticket info for listing
        ticket_id = ""
        ticket_id_prop = page.properties.get("Ticket ID", {})
        if ticket_id_prop.get("type") == "rich_text":
            rich_text = ticket_id_prop.get("rich_text", [])
            if rich_text:
                ticket_id = rich_text[0].get("plain_text", "")

        title_prop = page.properties.get("Title", {})
        ticket_title = ""
        if title_prop.get("type") == "title":
            title_arr = title_prop.get("title", [])
            if title_arr:
                ticket_title = title_arr[0].get("plain_text", "")

        agent_prop = page.properties.get("Agent Profile", {})
        agent = ""
        if agent_prop.get("type") == "select":
            select_obj = agent_prop.get("select")
            if select_obj:
                agent = select_obj.get("name", "")

        size_prop = page.properties.get("Size", {})
        size = ""
        if size_prop.get("type") == "select":
            select_obj = size_prop.get("select")
            if select_obj:
                size = select_obj.get("name", "")

        ticket_info = {
            "page_id": page.id,
            "ticket_id": ticket_id,
            "title": ticket_title,
            "agent": agent,
            "size": size,
        }
        tickets_by_status[status_name].append(ticket_info)

    return ProjectProgress(
        database_id=database_id,
        database_title=title,
        total=total,
        by_status=by_status,
        tickets_by_status=tickets_by_status,
    )


def list_tickets(
    client: NotionClient,
    database_id: str,
    status_filter: Optional[str] = None,
    size_filter: Optional[str] = None,
) -> Iterator[dict]:
    """List tickets with optional filtering.

    Args:
        client: NotionClient instance for API calls.
        database_id: ID of the project database.
        status_filter: Filter by status (optional).
        size_filter: Filter by size (optional).

    Yields:
        Dictionaries with ticket details:
        - page_id: Notion page ID
        - ticket_id: PROJ-XXX ID
        - title: Ticket title
        - status: Current status
        - size: T-shirt size
        - agent: Agent profile

    Example:
        for ticket in list_tickets(client, db_id, status_filter="In Progress"):
            print(f"{ticket['ticket_id']}: {ticket['title']}")
    """
    # Build filter if needed
    filters = []
    if status_filter:
        filters.append({
            "property": "Status",
            "status": {"equals": status_filter},
        })
    if size_filter:
        filters.append({
            "property": "Size",
            "select": {"equals": size_filter},
        })

    filter_arg = None
    if len(filters) == 1:
        filter_arg = filters[0]
    elif len(filters) > 1:
        filter_arg = {"and": filters}

    for page in query_database(client, database_id, filter=filter_arg):
        # Extract fields
        ticket_id = ""
        ticket_id_prop = page.properties.get("Ticket ID", {})
        if ticket_id_prop.get("type") == "rich_text":
            rich_text = ticket_id_prop.get("rich_text", [])
            if rich_text:
                ticket_id = rich_text[0].get("plain_text", "")

        title_prop = page.properties.get("Title", {})
        title = ""
        if title_prop.get("type") == "title":
            title_arr = title_prop.get("title", [])
            if title_arr:
                title = title_arr[0].get("plain_text", "")

        status_prop = page.properties.get("Status", {})
        status = ""
        if status_prop.get("type") == "status":
            status_obj = status_prop.get("status")
            if status_obj:
                status = status_obj.get("name", "")

        size_prop = page.properties.get("Size", {})
        size = ""
        if size_prop.get("type") == "select":
            select_obj = size_prop.get("select")
            if select_obj:
                size = select_obj.get("name", "")

        agent_prop = page.properties.get("Agent Profile", {})
        agent = ""
        if agent_prop.get("type") == "select":
            select_obj = agent_prop.get("select")
            if select_obj:
                agent = select_obj.get("name", "")

        yield {
            "page_id": page.id,
            "ticket_id": ticket_id,
            "title": title,
            "status": status,
            "size": size,
            "agent": agent,
        }
