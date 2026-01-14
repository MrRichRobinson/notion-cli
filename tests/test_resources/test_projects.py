"""
Tests for the Projects resource module.

Tests cover project workflow operations including:
- Creating project databases with standardized schema
- Adding tickets with auto-generated IDs
- Bulk importing tickets
- Updating ticket status
- Getting project progress
- Listing tickets with filters
"""

import pytest
from unittest.mock import MagicMock, call

from notion_cli.notion_api.resources.projects import (
    create_project_database,
    add_ticket,
    import_tickets,
    update_ticket_status,
    get_project_progress,
    list_tickets,
    TicketData,
    ProjectProgress,
    get_project_schema,
    _extract_ticket_number,
    _get_next_ticket_id,
    AGENT_PROFILES,
    SIZES,
    STATUSES,
)
from notion_cli.notion_api.types import Database, Page


@pytest.fixture
def mock_client():
    """Create a mock NotionClient."""
    return MagicMock()


@pytest.fixture
def project_db_response():
    """Sample project database API response."""
    return {
        "object": "database",
        "id": "db-proj-1234-5678-abcd-ef1234567890",
        "created_time": "2024-01-15T10:30:00.000Z",
        "last_edited_time": "2024-01-15T12:00:00.000Z",
        "title": [{"type": "text", "text": {"content": "Auth System"}, "plain_text": "Auth System"}],
        "parent": {
            "type": "page_id",
            "page_id": "parent-1234-5678-abcd-ef1234567890"
        },
        "data_sources": [
            {
                "id": "ds-proj-1234-5678-abcd-ef1234567890",
                "type": "default",
                "properties": {
                    "Title": {"id": "title", "type": "title", "title": {}},
                    "Ticket ID": {"id": "ticket_id", "type": "rich_text", "rich_text": {}},
                    "Status": {"id": "status", "type": "status", "status": {}},
                }
            }
        ],
        "archived": False,
        "url": "https://www.notion.so/Auth-System-db-proj-1234"
    }


@pytest.fixture
def ticket_page_response():
    """Sample ticket page API response."""
    return {
        "object": "page",
        "id": "page-ticket-1234-5678-abcd-ef1234567890",
        "created_time": "2024-01-15T10:30:00.000Z",
        "last_edited_time": "2024-01-15T12:00:00.000Z",
        "archived": False,
        "parent": {
            "type": "database_id",
            "database_id": "db-proj-1234-5678-abcd-ef1234567890"
        },
        "properties": {
            "Title": {
                "id": "title",
                "type": "title",
                "title": [{"type": "text", "text": {"content": "Implement auth"}, "plain_text": "Implement auth"}]
            },
            "Ticket ID": {
                "id": "ticket_id",
                "type": "rich_text",
                "rich_text": [{"type": "text", "text": {"content": "PROJ-001"}, "plain_text": "PROJ-001"}]
            },
            "Status": {
                "id": "status",
                "type": "status",
                "status": {"id": "1", "name": "Todo", "color": "default"}
            },
            "Size": {
                "id": "size",
                "type": "select",
                "select": {"id": "1", "name": "M", "color": "green"}
            },
            "Agent Profile": {
                "id": "agent",
                "type": "select",
                "select": {"id": "1", "name": "Backend", "color": "blue"}
            },
        },
        "url": "https://www.notion.so/Implement-auth-page-ticket-1234"
    }


class TestProjectSchema:
    """Tests for project schema definition."""

    def test_get_project_schema_structure(self):
        """Verify schema has all required properties."""
        schema = get_project_schema()

        assert "properties" in schema
        props = schema["properties"]

        # Check all required properties exist
        required_props = [
            "Title", "Ticket ID", "Description", "Acceptance Criteria",
            "Validation Approach", "Dependencies", "Size", "Agent Profile",
            "Status", "Review Notes"
        ]
        for prop in required_props:
            assert prop in props, f"Missing property: {prop}"

    def test_schema_title_is_title_type(self):
        """Verify Title is the title type property."""
        schema = get_project_schema()
        assert "title" in schema["properties"]["Title"]

    def test_schema_size_options(self):
        """Verify Size has correct select options."""
        schema = get_project_schema()
        size_options = schema["properties"]["Size"]["select"]["options"]
        size_names = [opt["name"] for opt in size_options]

        for size in SIZES:
            assert size in size_names

    def test_schema_agent_profile_options(self):
        """Verify Agent Profile has correct select options."""
        schema = get_project_schema()
        agent_options = schema["properties"]["Agent Profile"]["select"]["options"]
        agent_names = [opt["name"] for opt in agent_options]

        for agent in AGENT_PROFILES:
            assert agent in agent_names

    def test_schema_status_options(self):
        """Verify Status has correct status options."""
        schema = get_project_schema()
        status_options = schema["properties"]["Status"]["status"]["options"]
        status_names = [opt["name"] for opt in status_options]

        for status in STATUSES:
            assert status in status_names


class TestTicketIdExtraction:
    """Tests for ticket ID parsing and generation."""

    def test_extract_ticket_number_valid(self):
        """Extract number from valid ticket ID."""
        assert _extract_ticket_number("PROJ-001") == 1
        assert _extract_ticket_number("PROJ-042") == 42
        assert _extract_ticket_number("PROJ-999") == 999

    def test_extract_ticket_number_invalid(self):
        """Return 0 for invalid ticket IDs."""
        assert _extract_ticket_number("INVALID") == 0
        assert _extract_ticket_number("") == 0
        assert _extract_ticket_number("PROJ-") == 0
        assert _extract_ticket_number("PROJ-abc") == 0

    def test_extract_ticket_number_with_extra_text(self):
        """Handle ticket ID with surrounding text."""
        assert _extract_ticket_number("some text PROJ-123 more text") == 123


class TestCreateProjectDatabase:
    """Tests for create_project_database function."""

    def test_create_project_database(self, mock_client, project_db_response):
        """Create a new project database."""
        mock_client.post.return_value = project_db_response

        result = create_project_database(
            mock_client,
            parent_id="parent-1234-5678-abcd-ef1234567890",
            title="Auth System"
        )

        # Verify API call
        mock_client.post.assert_called_once()
        call_args = mock_client.post.call_args
        assert call_args[0][0] == "databases"

        json_data = call_args[1]["json_data"]
        assert json_data["parent"]["page_id"] == "parent-1234-5678-abcd-ef1234567890"
        assert json_data["title"][0]["text"]["content"] == "Auth System"
        assert "initial_data_source" in json_data
        assert "properties" in json_data["initial_data_source"]

        # Verify return type
        assert isinstance(result, Database)
        assert result.id == "db-proj-1234-5678-abcd-ef1234567890"


class TestAddTicket:
    """Tests for add_ticket function."""

    def test_add_ticket_basic(self, mock_client, project_db_response, ticket_page_response):
        """Add a ticket with basic info."""
        # Mock query_database to return empty (for next ID calculation)
        mock_client.get.return_value = project_db_response
        mock_client.post.side_effect = [
            {"results": [], "has_more": False},  # query response
            ticket_page_response  # create page response
        ]

        ticket = TicketData(
            title="Implement auth",
            size="M",
            agent_profile="Backend",
        )

        result = add_ticket(mock_client, "db-id", ticket)

        assert isinstance(result, Page)

    def test_add_ticket_with_explicit_id(self, mock_client, ticket_page_response):
        """Add a ticket with explicit ticket ID."""
        mock_client.post.return_value = ticket_page_response

        ticket = TicketData(title="Test ticket")

        result = add_ticket(mock_client, "db-id", ticket, ticket_id="PROJ-100")

        # Verify ticket ID was used in API call
        call_args = mock_client.post.call_args
        props = call_args[1]["json_data"]["properties"]
        ticket_id_text = props["Ticket ID"]["rich_text"][0]["text"]["content"]
        assert ticket_id_text == "PROJ-100"

    def test_add_ticket_all_fields(self, mock_client, ticket_page_response):
        """Add a ticket with all fields populated."""
        mock_client.post.return_value = ticket_page_response

        ticket = TicketData(
            title="Full ticket",
            description="Build the thing",
            acceptance_criteria="Tests pass",
            validation_approach="Unit tests",
            dependencies="PROJ-001, PROJ-002",
            size="L",
            agent_profile="Architect",
            status="Todo",
            review_notes="Initial",
        )

        add_ticket(mock_client, "db-id", ticket, ticket_id="PROJ-005")

        # Verify all properties in API call
        call_args = mock_client.post.call_args
        props = call_args[1]["json_data"]["properties"]

        assert props["Title"]["title"][0]["text"]["content"] == "Full ticket"
        assert props["Description"]["rich_text"][0]["text"]["content"] == "Build the thing"
        assert props["Size"]["select"]["name"] == "L"
        assert props["Agent Profile"]["select"]["name"] == "Architect"


class TestImportTickets:
    """Tests for import_tickets function."""

    def test_import_tickets_empty(self, mock_client, project_db_response):
        """Import empty list returns empty list."""
        mock_client.get.return_value = project_db_response
        mock_client.post.return_value = {"results": [], "has_more": False}

        result = import_tickets(mock_client, "db-id", [])

        assert result == []

    def test_import_tickets_sequential_ids(self, mock_client, project_db_response, ticket_page_response):
        """Import multiple tickets with sequential IDs."""
        mock_client.get.return_value = project_db_response

        # First call is query for existing tickets, rest are creates
        responses = [
            {"results": [], "has_more": False},  # No existing tickets
        ]
        # Add responses for each ticket create
        for i in range(3):
            resp = ticket_page_response.copy()
            resp["properties"] = ticket_page_response["properties"].copy()
            responses.append(resp)

        mock_client.post.side_effect = responses

        tickets = [
            {"title": "Task 1"},
            {"title": "Task 2"},
            {"title": "Task 3"},
        ]

        result = import_tickets(mock_client, "db-id", tickets)

        assert len(result) == 3

    def test_import_tickets_with_dependencies(self, mock_client, project_db_response, ticket_page_response):
        """Import tickets with dependencies converted from list to string."""
        mock_client.get.return_value = project_db_response
        mock_client.post.side_effect = [
            {"results": [], "has_more": False},
            ticket_page_response,
        ]

        tickets = [
            {"title": "Task", "dependencies": ["PROJ-001", "PROJ-002"]},
        ]

        import_tickets(mock_client, "db-id", tickets)

        # Check the create call (second call, first is query)
        create_call = mock_client.post.call_args_list[1]
        props = create_call[1]["json_data"]["properties"]
        deps_text = props["Dependencies"]["rich_text"][0]["text"]["content"]
        assert deps_text == "PROJ-001, PROJ-002"


class TestUpdateTicketStatus:
    """Tests for update_ticket_status function."""

    def test_update_status_valid(self, mock_client, ticket_page_response):
        """Update ticket to valid status."""
        ticket_page_response["properties"]["Status"]["status"]["name"] = "In Progress"
        mock_client.patch.return_value = ticket_page_response

        result = update_ticket_status(mock_client, "page-id", "In Progress")

        mock_client.patch.assert_called_once()
        call_args = mock_client.patch.call_args
        props = call_args[1]["json_data"]["properties"]
        assert props["Status"]["status"]["name"] == "In Progress"

        assert isinstance(result, Page)

    def test_update_status_with_review_notes(self, mock_client, ticket_page_response):
        """Update status with review notes."""
        mock_client.patch.return_value = ticket_page_response

        update_ticket_status(mock_client, "page-id", "Done", review_notes="LGTM!")

        call_args = mock_client.patch.call_args
        props = call_args[1]["json_data"]["properties"]
        assert "Review Notes" in props
        assert props["Review Notes"]["rich_text"][0]["text"]["content"] == "LGTM!"

    def test_update_status_invalid_raises(self, mock_client):
        """Invalid status raises ValueError."""
        with pytest.raises(ValueError) as exc_info:
            update_ticket_status(mock_client, "page-id", "Invalid Status")

        assert "Invalid status" in str(exc_info.value)


class TestGetProjectProgress:
    """Tests for get_project_progress function."""

    def test_get_progress_empty_project(self, mock_client, project_db_response):
        """Get progress for empty project."""
        mock_client.get.return_value = project_db_response
        mock_client.post.return_value = {"results": [], "has_more": False}

        result = get_project_progress(mock_client, "db-id")

        assert isinstance(result, ProjectProgress)
        assert result.total == 0
        assert result.by_status["Todo"] == 0
        assert result.by_status["Done"] == 0

    def test_get_progress_with_tickets(self, mock_client, project_db_response, ticket_page_response):
        """Get progress with tickets in various statuses."""
        mock_client.get.return_value = project_db_response

        # Create tickets in different statuses
        tickets = []
        for status in ["Todo", "Todo", "In Progress", "Done"]:
            t = ticket_page_response.copy()
            t["properties"] = ticket_page_response["properties"].copy()
            t["properties"]["Status"] = {
                "type": "status",
                "status": {"name": status}
            }
            tickets.append(t)

        mock_client.post.return_value = {"results": tickets, "has_more": False}

        result = get_project_progress(mock_client, "db-id")

        assert result.total == 4
        assert result.by_status["Todo"] == 2
        assert result.by_status["In Progress"] == 1
        assert result.by_status["Done"] == 1


class TestListTickets:
    """Tests for list_tickets function."""

    def test_list_all_tickets(self, mock_client, project_db_response, ticket_page_response):
        """List all tickets without filter."""
        mock_client.get.return_value = project_db_response
        mock_client.post.return_value = {
            "results": [ticket_page_response],
            "has_more": False
        }

        results = list(list_tickets(mock_client, "db-id"))

        assert len(results) == 1
        assert results[0]["ticket_id"] == "PROJ-001"
        assert results[0]["title"] == "Implement auth"

    def test_list_tickets_with_status_filter(self, mock_client, project_db_response, ticket_page_response):
        """List tickets filtered by status."""
        mock_client.get.return_value = project_db_response
        mock_client.post.return_value = {
            "results": [ticket_page_response],
            "has_more": False
        }

        list(list_tickets(mock_client, "db-id", status_filter="In Progress"))

        # Verify filter was passed to query
        call_args = mock_client.post.call_args
        body = call_args[1]["json_data"]
        assert "filter" in body
        assert body["filter"]["property"] == "Status"
        assert body["filter"]["status"]["equals"] == "In Progress"

    def test_list_tickets_with_size_filter(self, mock_client, project_db_response, ticket_page_response):
        """List tickets filtered by size."""
        mock_client.get.return_value = project_db_response
        mock_client.post.return_value = {
            "results": [ticket_page_response],
            "has_more": False
        }

        list(list_tickets(mock_client, "db-id", size_filter="L"))

        call_args = mock_client.post.call_args
        body = call_args[1]["json_data"]
        assert body["filter"]["property"] == "Size"
        assert body["filter"]["select"]["equals"] == "L"

    def test_list_tickets_combined_filters(self, mock_client, project_db_response, ticket_page_response):
        """List tickets with multiple filters."""
        mock_client.get.return_value = project_db_response
        mock_client.post.return_value = {
            "results": [ticket_page_response],
            "has_more": False
        }

        list(list_tickets(mock_client, "db-id", status_filter="Todo", size_filter="M"))

        call_args = mock_client.post.call_args
        body = call_args[1]["json_data"]
        assert "and" in body["filter"]
        assert len(body["filter"]["and"]) == 2


class TestTicketDataClass:
    """Tests for TicketData dataclass."""

    def test_ticket_data_defaults(self):
        """Verify TicketData has correct defaults."""
        ticket = TicketData(title="Test")

        assert ticket.title == "Test"
        assert ticket.description == ""
        assert ticket.size == "M"
        assert ticket.agent_profile == "Full-Stack"
        assert ticket.status == "Todo"

    def test_ticket_data_all_fields(self):
        """Create TicketData with all fields."""
        ticket = TicketData(
            title="Full ticket",
            description="Description",
            acceptance_criteria="Criteria",
            validation_approach="Validation",
            dependencies="PROJ-001",
            size="XL",
            agent_profile="QA",
            status="In Progress",
            review_notes="Notes",
        )

        assert ticket.title == "Full ticket"
        assert ticket.size == "XL"
        assert ticket.agent_profile == "QA"
        assert ticket.status == "In Progress"


class TestConstants:
    """Tests for module constants."""

    def test_agent_profiles(self):
        """Verify agent profiles list."""
        expected = ["Backend", "Frontend", "DevOps", "Reviewer", "Full-Stack", "Architect", "QA"]
        assert AGENT_PROFILES == expected

    def test_sizes(self):
        """Verify sizes list."""
        expected = ["XS", "S", "M", "L", "XL"]
        assert SIZES == expected

    def test_statuses(self):
        """Verify statuses list."""
        expected = ["Todo", "In Progress", "In Review", "Done", "Blocked"]
        assert STATUSES == expected
