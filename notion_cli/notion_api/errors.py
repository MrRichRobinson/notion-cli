"""
Custom exceptions for Notion CLI.

Provides a hierarchy of exceptions for different error types,
with mapping to appropriate CLI exit codes.
"""

from __future__ import annotations

import sys
from functools import wraps
from typing import Callable, Optional, TypeVar

F = TypeVar('F', bound=Callable)


# Exit code mapping
EXIT_SUCCESS = 0
EXIT_NOTION_ERROR = 1      # Notion API errors (404, validation, etc.)
EXIT_CLI_MISUSE = 2        # CLI misuse (bad args, JSON parse errors)
EXIT_TRANSIENT_ERROR = 3   # Transient errors (timeouts, 429 after retries)


class NotionError(Exception):
    """
    Base exception for all Notion-related errors.

    Attributes:
        message: Human-readable error message.
        status_code: HTTP status code if from API response.
        code: Notion error code if provided.
        exit_code: Suggested CLI exit code.
    """

    exit_code = EXIT_NOTION_ERROR

    def __init__(
        self,
        message: str,
        status_code: Optional[int] = None,
        code: Optional[str] = None,
        request_id: Optional[str] = None,
    ):
        self.message = message
        self.status_code = status_code
        self.code = code
        self.request_id = request_id
        super().__init__(self._format_message())

    def _format_message(self) -> str:
        """Format the full error message with optional details."""
        parts = [self.message]
        if self.status_code:
            parts.append(f"(HTTP {self.status_code})")
        if self.code:
            parts.append(f"[{self.code}]")
        if self.request_id:
            parts.append(f"Request ID: {self.request_id}")
        return " ".join(parts)


class AuthenticationError(NotionError):
    """
    Raised when authentication fails.

    Common causes:
    - Missing API key
    - Invalid API key
    - Expired API key
    """

    exit_code = EXIT_NOTION_ERROR

    def __init__(self, message: str = "Authentication failed"):
        super().__init__(message, status_code=401)


class RateLimitError(NotionError):
    """
    Raised when rate limit is exceeded and retries are exhausted.

    Attributes:
        retry_after: Seconds to wait before retrying (from Retry-After header).
    """

    exit_code = EXIT_TRANSIENT_ERROR

    def __init__(
        self,
        message: str = "Rate limit exceeded",
        retry_after: Optional[int] = None,
        request_id: Optional[str] = None,
    ):
        self.retry_after = retry_after
        super().__init__(message, status_code=429, request_id=request_id)


class NotFoundError(NotionError):
    """
    Raised when a requested resource is not found.

    Common causes:
    - Invalid page/database/block ID
    - Resource was deleted
    - Integration doesn't have access to the resource
    """

    exit_code = EXIT_NOTION_ERROR

    def __init__(
        self,
        message: str = "Resource not found",
        resource_type: Optional[str] = None,
        resource_id: Optional[str] = None,
        request_id: Optional[str] = None,
    ):
        self.resource_type = resource_type
        self.resource_id = resource_id
        if resource_type and resource_id:
            message = f"{resource_type} not found: {resource_id}"
        super().__init__(message, status_code=404, request_id=request_id)


class ValidationError(NotionError):
    """
    Raised when request validation fails.

    Common causes:
    - Invalid JSON body
    - Missing required fields
    - Invalid field values
    - Invalid filter/sort syntax
    """

    exit_code = EXIT_NOTION_ERROR

    def __init__(
        self,
        message: str = "Validation failed",
        field: Optional[str] = None,
        request_id: Optional[str] = None,
    ):
        self.field = field
        if field:
            message = f"Validation failed for field '{field}': {message}"
        super().__init__(message, status_code=400, request_id=request_id)


class PermissionError(NotionError):
    """
    Raised when the integration lacks permission for an operation.

    Common causes:
    - Page/database not shared with integration
    - Required capability not enabled (e.g., comment capability)
    - Trying to modify a resource without write access
    """

    exit_code = EXIT_NOTION_ERROR

    def __init__(
        self,
        message: str = "Permission denied",
        capability: Optional[str] = None,
        request_id: Optional[str] = None,
    ):
        self.capability = capability
        if capability:
            message = f"Permission denied: {capability} capability required"
        super().__init__(message, status_code=403, request_id=request_id)


class ServerError(NotionError):
    """
    Raised for server-side errors (5xx).

    These are typically transient and can be retried.
    """

    exit_code = EXIT_TRANSIENT_ERROR

    def __init__(
        self,
        message: str = "Server error",
        status_code: int = 500,
        request_id: Optional[str] = None,
    ):
        super().__init__(message, status_code=status_code, request_id=request_id)


class CLIError(Exception):
    """
    Raised for CLI-specific errors (not API-related).

    Examples:
    - Invalid command line arguments
    - JSON parse errors in input
    - File not found for @file.json input
    """

    exit_code = EXIT_CLI_MISUSE

    def __init__(self, message: str):
        self.message = message
        super().__init__(message)


class JSONParseError(CLIError):
    """Raised when JSON input cannot be parsed."""

    def __init__(self, message: str = "Invalid JSON input", source: Optional[str] = None):
        self.source = source
        if source:
            message = f"{message} (from {source})"
        super().__init__(message)


def error_from_response(response_data: dict, status_code: int) -> NotionError:
    """
    Create appropriate exception from API error response.

    Args:
        response_data: Parsed JSON response body.
        status_code: HTTP status code.

    Returns:
        Appropriate NotionError subclass.
    """
    message = response_data.get("message", "Unknown error")
    code = response_data.get("code")
    request_id = response_data.get("request_id")

    if status_code == 400:
        return ValidationError(message, request_id=request_id)
    elif status_code == 401:
        return AuthenticationError(message)
    elif status_code == 403:
        return PermissionError(message, request_id=request_id)
    elif status_code == 404:
        return NotFoundError(message, request_id=request_id)
    elif status_code == 429:
        return RateLimitError(message, request_id=request_id)
    elif status_code >= 500:
        return ServerError(message, status_code=status_code, request_id=request_id)
    else:
        return NotionError(message, status_code=status_code, code=code, request_id=request_id)


def cli_error_handler(func: F) -> F:
    """
    Decorator to catch CLI and API errors and print to stderr.

    Catches NotionError and CLIError exceptions, prints user-friendly
    messages to stderr, and returns appropriate exit codes.

    Usage:
        @cli_error_handler
        def handle_pages_get(args):
            page_id = normalize_id(args.page_id)
            # ...

    Args:
        func: Handler function to wrap.

    Returns:
        Wrapped function that handles errors gracefully.
    """
    @wraps(func)
    def wrapper(*args, **kwargs):
        try:
            return func(*args, **kwargs)
        except CLIError as e:
            print(f"Error: {e.message}", file=sys.stderr)
            return e.exit_code
        except NotionError as e:
            print(f"Error: {e.message}", file=sys.stderr)
            return e.exit_code
        except ValueError as e:
            # Handle validation errors from utils like normalize_id
            print(f"Error: {e}", file=sys.stderr)
            return EXIT_CLI_MISUSE
        except Exception as e:
            print(f"Unexpected error: {e}", file=sys.stderr)
            return EXIT_NOTION_ERROR
    return wrapper  # type: ignore[return-value]
