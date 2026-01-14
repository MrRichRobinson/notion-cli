"""
Tests for the projects CLI commands.

Tests cover command-line argument parsing and help output for:
- projects create
- projects add-ticket
- projects import-tickets
- projects update-status
- projects progress
- projects list
"""

from __future__ import annotations

import io
import json
import sys
import tempfile
from unittest.mock import patch, MagicMock

import pytest

from notion_cli.cli import create_parser, main
from notion_cli.notion_api.errors import EXIT_SUCCESS
from notion_cli.notion_api.resources.projects import AGENT_PROFILES, SIZES, STATUSES


class TestProjectsHelpOutput:
    """Tests for projects help output."""

    def test_help_shows_projects(self, capsys):
        """Test that main --help lists projects command."""
        with pytest.raises(SystemExit) as exc_info:
            main(["--help"])

        assert exc_info.value.code == 0
        captured = capsys.readouterr()
        assert "projects" in captured.out

    def test_projects_help(self, capsys):
        """Test that projects --help shows all subcommands."""
        with pytest.raises(SystemExit) as exc_info:
            main(["projects", "--help"])

        assert exc_info.value.code == 0
        captured = capsys.readouterr()

        # All subcommands should be listed
        assert "create" in captured.out
        assert "add-ticket" in captured.out
        assert "import-tickets" in captured.out
        assert "update-status" in captured.out
        assert "progress" in captured.out
        assert "list" in captured.out

    def test_projects_create_help(self, capsys):
        """Test that projects create --help shows options."""
        with pytest.raises(SystemExit) as exc_info:
            main(["projects", "create", "--help"])

        assert exc_info.value.code == 0
        captured = capsys.readouterr()

        assert "title" in captured.out.lower()
        assert "--parent-page" in captured.out

    def test_projects_add_ticket_help(self, capsys):
        """Test that projects add-ticket --help shows all options."""
        with pytest.raises(SystemExit) as exc_info:
            main(["projects", "add-ticket", "--help"])

        assert exc_info.value.code == 0
        captured = capsys.readouterr()

        assert "database_id" in captured.out
        assert "--description" in captured.out
        assert "--size" in captured.out
        assert "--agent" in captured.out

    def test_projects_import_tickets_help(self, capsys):
        """Test that projects import-tickets --help shows options."""
        with pytest.raises(SystemExit) as exc_info:
            main(["projects", "import-tickets", "--help"])

        assert exc_info.value.code == 0
        captured = capsys.readouterr()

        assert "--file" in captured.out

    def test_projects_update_status_help(self, capsys):
        """Test that projects update-status --help shows options."""
        with pytest.raises(SystemExit) as exc_info:
            main(["projects", "update-status", "--help"])

        assert exc_info.value.code == 0
        captured = capsys.readouterr()

        assert "--status" in captured.out
        assert "--review-notes" in captured.out

    def test_projects_progress_help(self, capsys):
        """Test that projects progress --help shows options."""
        with pytest.raises(SystemExit) as exc_info:
            main(["projects", "progress", "--help"])

        assert exc_info.value.code == 0
        captured = capsys.readouterr()

        assert "database_id" in captured.out

    def test_projects_list_help(self, capsys):
        """Test that projects list --help shows filter options."""
        with pytest.raises(SystemExit) as exc_info:
            main(["projects", "list", "--help"])

        assert exc_info.value.code == 0
        captured = capsys.readouterr()

        assert "--status" in captured.out
        assert "--size" in captured.out


class TestProjectsArgumentParsing:
    """Tests for projects command argument parsing."""

    def test_projects_create_args(self):
        """Test projects create argument parsing."""
        parser = create_parser()

        args = parser.parse_args([
            "projects", "create",
            "My Project",
            "--parent-page", "parent-id-123"
        ])

        assert args.command == "projects"
        assert args.subcommand == "create"
        assert args.title == "My Project"
        assert args.parent_page == "parent-id-123"

    def test_projects_create_requires_parent_page(self):
        """Test that projects create requires --parent-page."""
        parser = create_parser()

        with pytest.raises(SystemExit):
            parser.parse_args(["projects", "create", "My Project"])

    def test_projects_add_ticket_args(self):
        """Test projects add-ticket argument parsing."""
        parser = create_parser()

        args = parser.parse_args([
            "projects", "add-ticket",
            "db-id-123",
            "Implement feature",
            "--description", "Build the thing",
            "--size", "L",
            "--agent", "Backend"
        ])

        assert args.database_id == "db-id-123"
        assert args.title == "Implement feature"
        assert args.description == "Build the thing"
        assert args.size == "L"
        assert args.agent == "Backend"

    def test_projects_add_ticket_defaults(self):
        """Test projects add-ticket default values."""
        parser = create_parser()

        args = parser.parse_args([
            "projects", "add-ticket",
            "db-id",
            "Simple ticket"
        ])

        assert args.size == "M"
        assert args.agent == "Full-Stack"

    def test_projects_add_ticket_invalid_size(self):
        """Test that invalid size is rejected."""
        parser = create_parser()

        with pytest.raises(SystemExit):
            parser.parse_args([
                "projects", "add-ticket",
                "db-id", "Ticket",
                "--size", "XXXL"  # Invalid
            ])

    def test_projects_add_ticket_invalid_agent(self):
        """Test that invalid agent is rejected."""
        parser = create_parser()

        with pytest.raises(SystemExit):
            parser.parse_args([
                "projects", "add-ticket",
                "db-id", "Ticket",
                "--agent", "InvalidAgent"
            ])

    def test_projects_import_tickets_args(self):
        """Test projects import-tickets argument parsing."""
        parser = create_parser()

        args = parser.parse_args([
            "projects", "import-tickets",
            "db-id-123",
            "--file", "tickets.json"
        ])

        assert args.database_id == "db-id-123"
        assert args.file == "tickets.json"

    def test_projects_import_tickets_stdin(self):
        """Test projects import-tickets with stdin."""
        parser = create_parser()

        args = parser.parse_args([
            "projects", "import-tickets",
            "db-id",
            "--file", "-"
        ])

        assert args.file == "-"

    def test_projects_update_status_args(self):
        """Test projects update-status argument parsing."""
        parser = create_parser()

        args = parser.parse_args([
            "projects", "update-status",
            "page-id-123",
            "--status", "In Progress",
            "--review-notes", "Looking good"
        ])

        assert args.page_id == "page-id-123"
        assert args.status == "In Progress"
        assert args.review_notes == "Looking good"

    def test_projects_update_status_invalid_status(self):
        """Test that invalid status is rejected."""
        parser = create_parser()

        with pytest.raises(SystemExit):
            parser.parse_args([
                "projects", "update-status",
                "page-id",
                "--status", "Invalid Status"
            ])

    def test_projects_update_status_requires_status(self):
        """Test that update-status requires --status."""
        parser = create_parser()

        with pytest.raises(SystemExit):
            parser.parse_args([
                "projects", "update-status",
                "page-id"
            ])

    def test_projects_progress_args(self):
        """Test projects progress argument parsing."""
        parser = create_parser()

        args = parser.parse_args([
            "projects", "progress",
            "db-id-123"
        ])

        assert args.database_id == "db-id-123"

    def test_projects_list_args(self):
        """Test projects list argument parsing."""
        parser = create_parser()

        args = parser.parse_args([
            "projects", "list",
            "db-id-123",
            "--status", "Todo",
            "--size", "S"
        ])

        assert args.database_id == "db-id-123"
        assert args.status == "Todo"
        assert args.size == "S"

    def test_projects_list_no_filters(self):
        """Test projects list without filters."""
        parser = create_parser()

        args = parser.parse_args([
            "projects", "list",
            "db-id"
        ])

        assert args.status is None
        assert args.size is None


class TestProjectsWithoutSubcommand:
    """Tests for projects command without subcommand."""

    def test_projects_without_subcommand_shows_help(self, capsys):
        """Test that 'notion projects' without subcommand shows help."""
        exit_code = main(["projects"])

        captured = capsys.readouterr()
        assert exit_code == EXIT_SUCCESS
        # Should show projects help with subcommands listed
        assert "create" in captured.out or "add-ticket" in captured.out


class TestProjectsHandlersMocked:
    """Tests for projects handlers with mocked API calls."""

    @patch("notion_cli.cli.get_client")
    @patch("notion_cli.cli.create_project_database")
    def test_handle_projects_create(self, mock_create_db, mock_get_client, capsys):
        """Test projects create handler."""
        mock_db = MagicMock()
        mock_db.id = "new-db-id"
        mock_db.raw = {"url": "https://notion.so/test"}
        mock_create_db.return_value = mock_db

        exit_code = main([
            "--api-key", "test-key",
            "projects", "create",
            "Test Project",
            "--parent-page", "parent-123"
        ])

        assert exit_code == EXIT_SUCCESS
        mock_create_db.assert_called_once()
        captured = capsys.readouterr()
        assert "new-db-id" in captured.out

    @patch("notion_cli.cli.get_client")
    @patch("notion_cli.cli.add_ticket")
    def test_handle_projects_add_ticket(self, mock_add_ticket, mock_get_client, capsys):
        """Test projects add-ticket handler."""
        mock_page = MagicMock()
        mock_page.id = "ticket-page-id"
        mock_page.properties = {
            "Ticket ID": {
                "type": "rich_text",
                "rich_text": [{"plain_text": "PROJ-001"}]
            }
        }
        mock_page.raw = {"url": "https://notion.so/ticket"}
        mock_add_ticket.return_value = mock_page

        exit_code = main([
            "--api-key", "test-key",
            "projects", "add-ticket",
            "db-123",
            "Test ticket",
            "--size", "S"
        ])

        assert exit_code == EXIT_SUCCESS
        mock_add_ticket.assert_called_once()
        captured = capsys.readouterr()
        assert "PROJ-001" in captured.out

    @patch("notion_cli.cli.get_client")
    @patch("notion_cli.cli.update_ticket_status")
    def test_handle_projects_update_status(self, mock_update, mock_get_client, capsys):
        """Test projects update-status handler."""
        mock_page = MagicMock()
        mock_page.id = "page-id"
        mock_update.return_value = mock_page

        exit_code = main([
            "--api-key", "test-key",
            "projects", "update-status",
            "page-123",
            "--status", "Done",
            "--review-notes", "LGTM"
        ])

        assert exit_code == EXIT_SUCCESS
        mock_update.assert_called_once()
        call_args = mock_update.call_args
        assert call_args[0][1] == "page-123"
        assert call_args[0][2] == "Done"
        assert call_args[1]["review_notes"] == "LGTM"

    @patch("notion_cli.cli.get_client")
    @patch("notion_cli.cli.get_project_progress")
    def test_handle_projects_progress(self, mock_progress, mock_get_client, capsys):
        """Test projects progress handler."""
        from notion_cli.notion_api.resources.projects import ProjectProgress

        mock_progress.return_value = ProjectProgress(
            database_id="db-123",
            database_title="Test Project",
            total=5,
            by_status={"Todo": 2, "In Progress": 2, "Done": 1, "In Review": 0, "Blocked": 0},
            tickets_by_status={
                "Todo": [],
                "In Progress": [
                    {"page_id": "p1", "ticket_id": "PROJ-001", "title": "Task 1", "agent": "Backend", "size": "M"}
                ],
                "Done": [],
                "In Review": [],
                "Blocked": [],
            }
        )

        exit_code = main([
            "--api-key", "test-key",
            "projects", "progress",
            "db-123"
        ])

        assert exit_code == EXIT_SUCCESS
        captured = capsys.readouterr()
        assert "Test Project" in captured.out
        assert "Todo" in captured.out

    @patch("notion_cli.cli.get_client")
    @patch("notion_cli.cli.list_tickets")
    def test_handle_projects_list(self, mock_list, mock_get_client, capsys):
        """Test projects list handler."""
        mock_list.return_value = iter([
            {
                "page_id": "p1",
                "ticket_id": "PROJ-001",
                "title": "First ticket",
                "status": "Todo",
                "size": "M",
                "agent": "Backend",
            },
            {
                "page_id": "p2",
                "ticket_id": "PROJ-002",
                "title": "Second ticket",
                "status": "Todo",
                "size": "L",
                "agent": "Frontend",
            },
        ])

        exit_code = main([
            "--api-key", "test-key",
            "-o", "table",
            "projects", "list",
            "db-123",
            "--status", "Todo"
        ])

        assert exit_code == EXIT_SUCCESS
        mock_list.assert_called_once()
        call_args = mock_list.call_args
        assert call_args[1]["status_filter"] == "Todo"


class TestProjectsImportWithFile:
    """Tests for projects import-tickets with file input."""

    @patch("notion_cli.cli.get_client")
    @patch("notion_cli.cli.import_tickets")
    def test_import_from_file(self, mock_import, mock_get_client, tmp_path, capsys):
        """Test importing tickets from JSON file."""
        # Create test JSON file
        json_file = tmp_path / "tickets.json"
        test_data = [
            {"title": "Task 1", "size": "S"},
            {"title": "Task 2", "size": "M"},
        ]
        json_file.write_text(json.dumps(test_data))

        mock_page1 = MagicMock()
        mock_page1.id = "page-1"
        mock_page1.properties = {
            "Ticket ID": {"type": "rich_text", "rich_text": [{"plain_text": "PROJ-001"}]}
        }
        mock_page2 = MagicMock()
        mock_page2.id = "page-2"
        mock_page2.properties = {
            "Ticket ID": {"type": "rich_text", "rich_text": [{"plain_text": "PROJ-002"}]}
        }
        mock_import.return_value = [mock_page1, mock_page2]

        exit_code = main([
            "--api-key", "test-key",
            "-o", "table",
            "projects", "import-tickets",
            "db-123",
            "--file", str(json_file)
        ])

        assert exit_code == EXIT_SUCCESS
        mock_import.assert_called_once()
        captured = capsys.readouterr()
        assert "Imported 2 tickets" in captured.out

    @patch("notion_cli.cli.get_client")
    @patch("notion_cli.cli.import_tickets")
    def test_import_from_stdin(self, mock_import, mock_get_client, capsys):
        """Test importing tickets from stdin."""
        test_data = [{"title": "Stdin task"}]

        mock_page = MagicMock()
        mock_page.id = "page-1"
        mock_page.properties = {
            "Ticket ID": {"type": "rich_text", "rich_text": [{"plain_text": "PROJ-001"}]}
        }
        mock_import.return_value = [mock_page]

        with patch.object(sys, "stdin", io.StringIO(json.dumps(test_data))):
            exit_code = main([
                "--api-key", "test-key",
                "projects", "import-tickets",
                "db-123",
                "--file", "-"
            ])

        assert exit_code == EXIT_SUCCESS

    def test_import_file_not_found(self, capsys):
        """Test error when import file not found."""
        exit_code = main([
            "--api-key", "test-key",
            "projects", "import-tickets",
            "db-123",
            "--file", "/nonexistent/file.json"
        ])

        # Should fail gracefully
        captured = capsys.readouterr()
        assert "Error" in captured.err or "not found" in captured.err.lower()

    def test_import_invalid_json(self, tmp_path, capsys):
        """Test error when import file has invalid JSON."""
        json_file = tmp_path / "bad.json"
        json_file.write_text("{invalid json")

        exit_code = main([
            "--api-key", "test-key",
            "projects", "import-tickets",
            "db-123",
            "--file", str(json_file)
        ])

        captured = capsys.readouterr()
        assert "Error" in captured.err or "JSON" in captured.err


class TestProjectsOutputFormats:
    """Tests for projects output format handling."""

    @patch("notion_cli.cli.get_client")
    @patch("notion_cli.cli.create_project_database")
    def test_create_json_output(self, mock_create_db, mock_get_client, capsys):
        """Test projects create with JSON output."""
        mock_db = MagicMock()
        mock_db.id = "db-id-123"
        mock_db.raw = {"url": "https://notion.so/test"}
        mock_create_db.return_value = mock_db

        exit_code = main([
            "--api-key", "test-key",
            "-o", "json",
            "projects", "create",
            "Test",
            "--parent-page", "parent-123"
        ])

        assert exit_code == EXIT_SUCCESS
        captured = capsys.readouterr()
        output = json.loads(captured.out)
        assert output["id"] == "db-id-123"

    @patch("notion_cli.cli.get_client")
    @patch("notion_cli.cli.get_project_progress")
    def test_progress_json_output(self, mock_progress, mock_get_client, capsys):
        """Test projects progress with JSON output."""
        from notion_cli.notion_api.resources.projects import ProjectProgress

        mock_progress.return_value = ProjectProgress(
            database_id="db-123",
            database_title="Test",
            total=3,
            by_status={"Todo": 1, "In Progress": 1, "Done": 1, "In Review": 0, "Blocked": 0},
            tickets_by_status={"Todo": [], "In Progress": [], "Done": [], "In Review": [], "Blocked": []}
        )

        exit_code = main([
            "--api-key", "test-key",
            "-o", "json",
            "projects", "progress",
            "db-123"
        ])

        assert exit_code == EXIT_SUCCESS
        captured = capsys.readouterr()
        output = json.loads(captured.out)
        assert output["total"] == 3
        assert "by_status" in output
