"""
Tests for error module.
"""

import pytest

from notion_cli.notion_api.errors import (
    NotionError,
    AuthenticationError,
    RateLimitError,
    NotFoundError,
    ValidationError,
    PermissionError,
    ServerError,
    CLIError,
    JSONParseError,
    error_from_response,
    EXIT_SUCCESS,
    EXIT_NOTION_ERROR,
    EXIT_CLI_MISUSE,
    EXIT_TRANSIENT_ERROR,
)


class TestNotionError:
    """Tests for base NotionError."""

    def test_basic_error(self):
        """Basic error with message only."""
        error = NotionError("Something went wrong")

        assert str(error) == "Something went wrong"
        assert error.message == "Something went wrong"
        assert error.exit_code == EXIT_NOTION_ERROR

    def test_error_with_status_code(self):
        """Error with HTTP status code."""
        error = NotionError("Not found", status_code=404)

        assert "(HTTP 404)" in str(error)
        assert error.status_code == 404

    def test_error_with_code(self):
        """Error with Notion error code."""
        error = NotionError("Invalid", code="validation_error")

        assert "[validation_error]" in str(error)
        assert error.code == "validation_error"

    def test_error_with_request_id(self):
        """Error includes request ID for debugging."""
        error = NotionError("Failed", request_id="req-12345")

        assert "Request ID: req-12345" in str(error)


class TestAuthenticationError:
    """Tests for AuthenticationError."""

    def test_default_message(self):
        """Default authentication error message."""
        error = AuthenticationError()

        assert "Authentication failed" in str(error)
        assert error.status_code == 401
        assert error.exit_code == EXIT_NOTION_ERROR

    def test_custom_message(self):
        """Custom authentication error message."""
        error = AuthenticationError("Invalid API key")

        assert "Invalid API key" in str(error)


class TestRateLimitError:
    """Tests for RateLimitError."""

    def test_rate_limit_error(self):
        """Rate limit error with retry-after."""
        error = RateLimitError(retry_after=30)

        assert error.status_code == 429
        assert error.retry_after == 30
        assert error.exit_code == EXIT_TRANSIENT_ERROR

    def test_rate_limit_default_message(self):
        """Default rate limit message."""
        error = RateLimitError()

        assert "Rate limit exceeded" in str(error)


class TestNotFoundError:
    """Tests for NotFoundError."""

    def test_not_found_basic(self):
        """Basic not found error."""
        error = NotFoundError()

        assert error.status_code == 404
        assert error.exit_code == EXIT_NOTION_ERROR

    def test_not_found_with_resource(self):
        """Not found with resource details."""
        error = NotFoundError(
            resource_type="Page",
            resource_id="page-12345"
        )

        assert "Page not found: page-12345" in str(error)
        assert error.resource_type == "Page"
        assert error.resource_id == "page-12345"


class TestValidationError:
    """Tests for ValidationError."""

    def test_validation_basic(self):
        """Basic validation error."""
        error = ValidationError("Invalid input")

        assert error.status_code == 400
        assert error.exit_code == EXIT_NOTION_ERROR

    def test_validation_with_field(self):
        """Validation error with field name."""
        error = ValidationError("must be a string", field="title")

        assert "field 'title'" in str(error)
        assert error.field == "title"


class TestPermissionError:
    """Tests for PermissionError."""

    def test_permission_basic(self):
        """Basic permission error."""
        error = PermissionError()

        assert error.status_code == 403
        assert "Permission denied" in str(error)

    def test_permission_with_capability(self):
        """Permission error with capability."""
        error = PermissionError(capability="comment")

        assert "comment capability required" in str(error)
        assert error.capability == "comment"


class TestServerError:
    """Tests for ServerError."""

    def test_server_error_500(self):
        """500 server error."""
        error = ServerError()

        assert error.status_code == 500
        assert error.exit_code == EXIT_TRANSIENT_ERROR

    def test_server_error_503(self):
        """503 service unavailable."""
        error = ServerError("Service unavailable", status_code=503)

        assert error.status_code == 503


class TestCLIError:
    """Tests for CLI-specific errors."""

    def test_cli_error(self):
        """CLI error has correct exit code."""
        error = CLIError("Invalid argument")

        assert error.exit_code == EXIT_CLI_MISUSE
        assert str(error) == "Invalid argument"


class TestJSONParseError:
    """Tests for JSONParseError."""

    def test_json_parse_basic(self):
        """Basic JSON parse error."""
        error = JSONParseError()

        assert error.exit_code == EXIT_CLI_MISUSE
        assert "Invalid JSON" in str(error)

    def test_json_parse_with_source(self):
        """JSON parse error with source."""
        error = JSONParseError(source="@file.json")

        assert "(from @file.json)" in str(error)
        assert error.source == "@file.json"


class TestErrorFromResponse:
    """Tests for error_from_response factory function."""

    def test_400_returns_validation_error(self):
        """400 response creates ValidationError."""
        error = error_from_response(
            {"message": "Invalid body", "code": "validation_error"},
            status_code=400
        )

        assert isinstance(error, ValidationError)

    def test_401_returns_authentication_error(self):
        """401 response creates AuthenticationError."""
        error = error_from_response(
            {"message": "Invalid token"},
            status_code=401
        )

        assert isinstance(error, AuthenticationError)

    def test_403_returns_permission_error(self):
        """403 response creates PermissionError."""
        error = error_from_response(
            {"message": "Access denied"},
            status_code=403
        )

        assert isinstance(error, PermissionError)

    def test_404_returns_not_found_error(self):
        """404 response creates NotFoundError."""
        error = error_from_response(
            {"message": "Page not found"},
            status_code=404
        )

        assert isinstance(error, NotFoundError)

    def test_429_returns_rate_limit_error(self):
        """429 response creates RateLimitError."""
        error = error_from_response(
            {"message": "Rate limited"},
            status_code=429
        )

        assert isinstance(error, RateLimitError)

    def test_500_returns_server_error(self):
        """500 response creates ServerError."""
        error = error_from_response(
            {"message": "Internal error"},
            status_code=500
        )

        assert isinstance(error, ServerError)

    def test_502_returns_server_error(self):
        """502 response creates ServerError."""
        error = error_from_response(
            {"message": "Bad gateway"},
            status_code=502
        )

        assert isinstance(error, ServerError)
        assert error.status_code == 502

    def test_unknown_status_returns_base_error(self):
        """Unknown status creates base NotionError."""
        error = error_from_response(
            {"message": "Unknown error", "code": "unknown"},
            status_code=418
        )

        assert type(error) is NotionError
        assert error.status_code == 418


class TestExitCodes:
    """Tests for exit code constants."""

    def test_exit_codes_are_distinct(self):
        """All exit codes are distinct values."""
        codes = [EXIT_SUCCESS, EXIT_NOTION_ERROR, EXIT_CLI_MISUSE, EXIT_TRANSIENT_ERROR]
        assert len(codes) == len(set(codes))

    def test_exit_success_is_zero(self):
        """Success exit code is 0."""
        assert EXIT_SUCCESS == 0
