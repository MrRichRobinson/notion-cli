"""
Tests for the Notion CLI argument parsing and command structure.
"""

from __future__ import annotations

import io
import json
import sys
import tempfile
from unittest.mock import patch

import pytest

from notion_cli.cli import (
    create_parser,
    main,
    parse_json_input,
    add_json_input_args,
)
from notion_cli.notion_api.errors import (
    EXIT_SUCCESS,
    EXIT_CLI_MISUSE,
    CLIError,
    JSONParseError,
)
from notion_cli import __version__


class TestHelpOutput:
    """Tests for help output and command listing."""

    def test_help_shows_all_resources(self, capsys):
        """Test that --help lists all resource commands."""
        with pytest.raises(SystemExit) as exc_info:
            main(["--help"])

        assert exc_info.value.code == 0
        captured = capsys.readouterr()

        # All resource commands should be listed
        assert "pages" in captured.out
        assert "databases" in captured.out
        assert "blocks" in captured.out
        assert "users" in captured.out
        assert "search" in captured.out
        assert "comments" in captured.out

    def test_pages_help(self, capsys):
        """Test that pages --help shows page subcommands."""
        with pytest.raises(SystemExit) as exc_info:
            main(["pages", "--help"])

        assert exc_info.value.code == 0
        captured = capsys.readouterr()

        # All page subcommands should be listed
        assert "get" in captured.out
        assert "create" in captured.out
        assert "update" in captured.out
        assert "archive" in captured.out

    def test_databases_help(self, capsys):
        """Test that databases --help shows database subcommands."""
        with pytest.raises(SystemExit) as exc_info:
            main(["databases", "--help"])

        assert exc_info.value.code == 0
        captured = capsys.readouterr()

        assert "get" in captured.out
        assert "create" in captured.out
        assert "update" in captured.out
        assert "query" in captured.out

    def test_blocks_help(self, capsys):
        """Test that blocks --help shows block subcommands."""
        with pytest.raises(SystemExit) as exc_info:
            main(["blocks", "--help"])

        assert exc_info.value.code == 0
        captured = capsys.readouterr()

        assert "get" in captured.out
        assert "update" in captured.out
        assert "delete" in captured.out
        assert "children" in captured.out
        assert "append" in captured.out

    def test_users_help(self, capsys):
        """Test that users --help shows user subcommands."""
        with pytest.raises(SystemExit) as exc_info:
            main(["users", "--help"])

        assert exc_info.value.code == 0
        captured = capsys.readouterr()

        assert "list" in captured.out
        assert "get" in captured.out
        assert "me" in captured.out

    def test_comments_help(self, capsys):
        """Test that comments --help shows comment subcommands."""
        with pytest.raises(SystemExit) as exc_info:
            main(["comments", "--help"])

        assert exc_info.value.code == 0
        captured = capsys.readouterr()

        assert "list" in captured.out
        assert "create" in captured.out

    def test_search_help(self, capsys):
        """Test that search --help shows search options."""
        with pytest.raises(SystemExit) as exc_info:
            main(["search", "--help"])

        assert exc_info.value.code == 0
        captured = capsys.readouterr()

        assert "query" in captured.out
        assert "--type" in captured.out
        assert "--limit" in captured.out


class TestVersion:
    """Tests for version output."""

    def test_version(self, capsys):
        """Test that --version shows version string."""
        with pytest.raises(SystemExit) as exc_info:
            main(["--version"])

        assert exc_info.value.code == 0
        captured = capsys.readouterr()

        assert __version__ in captured.out
        assert "notion" in captured.out


class TestExitCodes:
    """Tests for proper exit code handling."""

    def test_invalid_command_exit_code(self, capsys):
        """Test that invalid arguments return EXIT_CLI_MISUSE."""
        with pytest.raises(SystemExit) as exc_info:
            main(["--invalid-option-that-does-not-exist"])

        # argparse exits with 2 for invalid arguments
        assert exc_info.value.code == 2

    def test_no_command_shows_help(self, capsys):
        """Test that no command shows help and returns success."""
        exit_code = main([])

        assert exit_code == EXIT_SUCCESS
        captured = capsys.readouterr()
        assert "usage:" in captured.out.lower() or "notion" in captured.out

    def test_cli_error_returns_proper_code(self):
        """Test that CLIError exceptions return proper exit codes."""
        # This tests the error handling path
        parser = create_parser()

        # Parse a valid command structure
        args = parser.parse_args(["pages", "create", "--json", "invalid json"])

        # The handler itself prints "Not implemented" but doesn't parse JSON
        # So we test parse_json_input directly
        with pytest.raises(JSONParseError) as exc_info:
            parse_json_input("invalid json")

        assert exc_info.value.exit_code == EXIT_CLI_MISUSE


class TestJsonInput:
    """Tests for JSON input parsing."""

    def test_json_from_file(self, tmp_path):
        """Test that --json @file.json reads from file."""
        json_file = tmp_path / "test.json"
        test_data = {"key": "value", "number": 42}
        json_file.write_text(json.dumps(test_data))

        result = parse_json_input(f"@{json_file}")

        assert result == test_data

    def test_json_from_stdin(self):
        """Test that --json - reads from stdin."""
        test_data = {"stdin_key": "stdin_value"}

        with patch.object(sys, "stdin", io.StringIO(json.dumps(test_data))):
            result = parse_json_input("-")

        assert result == test_data

    def test_json_inline(self):
        """Test that inline JSON is parsed correctly."""
        test_data = {"inline": True, "count": 5}

        result = parse_json_input(json.dumps(test_data))

        assert result == test_data

    def test_json_none_returns_none(self):
        """Test that None input returns None."""
        result = parse_json_input(None)

        assert result is None

    def test_json_invalid_raises_error(self):
        """Test that invalid JSON raises JSONParseError."""
        with pytest.raises(JSONParseError) as exc_info:
            parse_json_input("{not valid json")

        assert "Invalid JSON" in str(exc_info.value)

    def test_json_file_not_found_raises_error(self):
        """Test that missing file raises JSONParseError."""
        with pytest.raises(JSONParseError) as exc_info:
            parse_json_input("@/nonexistent/file.json")

        assert "File not found" in str(exc_info.value)

    def test_json_file_invalid_json_raises_error(self, tmp_path):
        """Test that file with invalid JSON raises JSONParseError."""
        json_file = tmp_path / "bad.json"
        json_file.write_text("{invalid json content")

        with pytest.raises(JSONParseError) as exc_info:
            parse_json_input(f"@{json_file}")

        assert "Invalid JSON" in str(exc_info.value)


class TestGlobalOptions:
    """Tests for global options parsing."""

    def test_global_options_parsed(self):
        """Test that --api-key, --output, --verbose, --quiet are parsed."""
        parser = create_parser()

        args = parser.parse_args([
            "--api-key", "secret_test_key",
            "--output", "table",
            "--verbose",
            "pages", "get", "some-id"
        ])

        assert args.api_key == "secret_test_key"
        assert args.output == "table"
        assert args.verbose is True
        assert args.quiet is False

    def test_quiet_option_parsed(self):
        """Test that --quiet is parsed correctly."""
        parser = create_parser()

        args = parser.parse_args([
            "--quiet",
            "users", "me"
        ])

        assert args.quiet is True
        assert args.verbose is False

    def test_output_short_option(self):
        """Test that -o short option works."""
        parser = create_parser()

        args = parser.parse_args([
            "-o", "markdown",
            "search", "test"
        ])

        assert args.output == "markdown"

    def test_verbose_short_option(self):
        """Test that -v short option works."""
        parser = create_parser()

        args = parser.parse_args([
            "-v",
            "databases", "get", "db-id"
        ])

        assert args.verbose is True

    def test_output_format_choices(self):
        """Test that output format only accepts valid choices."""
        parser = create_parser()

        with pytest.raises(SystemExit):
            parser.parse_args(["--output", "invalid-format", "pages", "get", "id"])


class TestSubcommandParsing:
    """Tests for subcommand argument parsing."""

    def test_pages_get_requires_id(self):
        """Test that pages get requires page_id argument."""
        parser = create_parser()

        with pytest.raises(SystemExit):
            parser.parse_args(["pages", "get"])

    def test_pages_get_accepts_id(self):
        """Test that pages get accepts page_id argument."""
        parser = create_parser()

        args = parser.parse_args(["pages", "get", "test-page-id"])

        assert args.page_id == "test-page-id"
        assert args.command == "pages"
        assert args.subcommand == "get"

    def test_databases_query_accepts_filter_json(self):
        """Test that databases query accepts --json argument."""
        parser = create_parser()

        args = parser.parse_args([
            "databases", "query", "db-id",
            "--json", '{"filter": {"property": "Status"}}'
        ])

        assert args.database_id == "db-id"
        assert args.json == '{"filter": {"property": "Status"}}'

    def test_blocks_children_recursive_flag(self):
        """Test that blocks children accepts --recursive flag."""
        parser = create_parser()

        args = parser.parse_args([
            "blocks", "children", "block-id", "--recursive"
        ])

        assert args.block_id == "block-id"
        assert args.recursive is True

    def test_search_query_and_filter_type(self):
        """Test that search accepts query and --type."""
        parser = create_parser()

        args = parser.parse_args([
            "search",
            "meeting notes",
            "--type", "page"
        ])

        assert args.query == "meeting notes"
        assert args.type == "page"

    def test_comments_create_options(self):
        """Test that comments create accepts all options."""
        parser = create_parser()

        args = parser.parse_args([
            "comments", "create",
            "--page-id", "page-123",
            "--text", "Hello world"
        ])

        assert args.page_id == "page-123"
        assert args.text == "Hello world"


class TestStubHandlers:
    """Tests for stub handler behavior."""

    def test_pages_create_prints_not_implemented(self, capsys):
        """Test that stub handler prints 'Not implemented'."""
        exit_code = main(["pages", "create"])

        captured = capsys.readouterr()
        assert "Not implemented" in captured.err
        assert exit_code == EXIT_SUCCESS

    def test_users_me_prints_not_implemented(self, capsys):
        """Test that users me stub prints 'Not implemented'."""
        exit_code = main(["users", "me"])

        captured = capsys.readouterr()
        assert "Not implemented" in captured.err
        assert exit_code == EXIT_SUCCESS

    def test_blocks_get_prints_not_implemented(self, capsys):
        """Test that blocks get stub prints 'Not implemented'."""
        exit_code = main(["blocks", "get", "block-id"])

        captured = capsys.readouterr()
        assert "Not implemented" in captured.err
        assert exit_code == EXIT_SUCCESS


class TestCommandWithoutSubcommand:
    """Tests for commands that require subcommands."""

    def test_pages_without_subcommand_shows_help(self, capsys):
        """Test that 'notion pages' without subcommand shows help."""
        exit_code = main(["pages"])

        captured = capsys.readouterr()
        # Should show pages help with subcommands listed
        assert exit_code == EXIT_SUCCESS
        assert "get" in captured.out or "create" in captured.out

    def test_databases_without_subcommand_shows_help(self, capsys):
        """Test that 'notion databases' without subcommand shows help."""
        exit_code = main(["databases"])

        captured = capsys.readouterr()
        assert exit_code == EXIT_SUCCESS
        assert "query" in captured.out or "get" in captured.out
