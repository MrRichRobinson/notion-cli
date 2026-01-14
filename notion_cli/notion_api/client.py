"""
HTTP client for Notion API with adaptive rate limiting and retry logic.

Provides NotionClient class for making authenticated requests to the Notion API
with automatic rate limiting, retries on transient errors, and pagination support.
"""

from __future__ import annotations

import logging
import time
from typing import Any, Callable, Dict, Iterator, Optional

from notion_cli.notion_api.config import API_VERSION, get_api_key, mask_api_key
from notion_cli.notion_api.errors import (
    AuthenticationError,
    NotionError,
    PermissionError,
    RateLimitError,
    ServerError,
    ValidationError,
    error_from_response,
)

# HTTP client abstraction - prefer httpx, fall back to requests
try:
    import httpx
    _HTTP_CLIENT = httpx
except ImportError:
    import requests
    _HTTP_CLIENT = requests

logger = logging.getLogger(__name__)

# Notion API base URL
BASE_URL = "https://api.notion.com/v1"

# Status codes that should be retried
RETRYABLE_STATUS_CODES = {429, 502, 503, 504}

# Status codes that should NOT be retried
NON_RETRYABLE_STATUS_CODES = {400, 401, 403}

# Default retry configuration
DEFAULT_MAX_RETRIES = 3
DEFAULT_BASE_BACKOFF = 1.0  # seconds


class RateLimiter:
    """
    Adaptive rate limiter using monotonic time.

    This implementation doesn't penalize slow requests - it only enforces
    a minimum interval between the START of requests, not between completions.
    """

    def __init__(self, requests_per_second: float = 3.0):
        """
        Initialize rate limiter.

        Args:
            requests_per_second: Maximum requests per second allowed.
        """
        self.requests_per_second = requests_per_second
        self.min_interval = 1.0 / requests_per_second
        self._next_allowed_time: float = 0.0

    def wait(self) -> None:
        """
        Wait if necessary to respect rate limit.

        Uses monotonic time to track when the next request is allowed.
        Only sleeps if we're ahead of schedule.
        """
        now = time.monotonic()

        if now < self._next_allowed_time:
            sleep_time = self._next_allowed_time - now
            logger.debug(f"Rate limit: sleeping for {sleep_time:.3f}s")
            time.sleep(sleep_time)
            now = time.monotonic()

        # Schedule next allowed time from now
        self._next_allowed_time = now + self.min_interval

    def handle_429(self, retry_after: Optional[float] = None) -> None:
        """
        Handle a 429 response by updating next allowed time.

        Args:
            retry_after: Seconds to wait from Retry-After header.
        """
        now = time.monotonic()

        if retry_after is not None:
            # Use the server-specified wait time
            self._next_allowed_time = now + retry_after
            logger.debug(f"Rate limit: 429 received, waiting {retry_after}s (from Retry-After)")
        else:
            # Default: wait 1 second
            self._next_allowed_time = now + 1.0
            logger.debug("Rate limit: 429 received, waiting 1s (default)")


class NotionClient:
    """
    HTTP client for Notion API with rate limiting and retry support.

    Handles authentication, rate limiting, retries on transient errors,
    and conversion of error responses to appropriate exceptions.
    """

    def __init__(
        self,
        api_key: Optional[str] = None,
        api_version: str = API_VERSION,
        requests_per_second: float = 3.0,
        max_retries: int = DEFAULT_MAX_RETRIES,
        base_backoff: float = DEFAULT_BASE_BACKOFF,
        base_url: str = BASE_URL,
        timeout: float = 60.0,
    ):
        """
        Initialize the Notion client.

        Args:
            api_key: Notion API key. If not provided, will be loaded from
                     environment or config file.
            api_version: Notion API version to use.
            requests_per_second: Rate limit (requests per second).
            max_retries: Maximum number of retry attempts for transient errors.
            base_backoff: Base delay for exponential backoff (seconds).
            base_url: Base URL for the Notion API.
            timeout: Request timeout in seconds (default 60s for large databases).
        """
        self._api_key = api_key or get_api_key()
        self._api_version = api_version
        self._base_url = base_url
        self._max_retries = max_retries
        self._base_backoff = base_backoff
        self._timeout = timeout
        self._rate_limiter = RateLimiter(requests_per_second)

        # Log initialization (with masked key for security)
        logger.info(
            f"NotionClient initialized with API key: {mask_api_key(self._api_key)}"
        )

    @property
    def headers(self) -> Dict[str, str]:
        """Get required headers for Notion API requests."""
        return {
            "Authorization": f"Bearer {self._api_key}",
            "Notion-Version": self._api_version,
            "Content-Type": "application/json",
        }

    def _request(
        self,
        method: str,
        endpoint: str,
        json_data: Optional[Dict[str, Any]] = None,
        params: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        """
        Make an HTTP request to the Notion API with rate limiting and retries.

        Args:
            method: HTTP method (GET, POST, PATCH, DELETE).
            endpoint: API endpoint (relative to base URL).
            json_data: JSON body for POST/PATCH requests.
            params: Query parameters.

        Returns:
            Parsed JSON response.

        Raises:
            AuthenticationError: For 401 responses.
            PermissionError: For 403 responses.
            ValidationError: For 400 responses.
            RateLimitError: For 429 responses after retries exhausted.
            ServerError: For 5xx responses after retries exhausted.
            NotionError: For other error responses.
        """
        url = f"{self._base_url}/{endpoint.lstrip('/')}"

        # Log request (without sensitive data)
        logger.debug(f"Request: {method} {url}")

        last_exception: Optional[Exception] = None

        for attempt in range(self._max_retries + 1):
            # Wait for rate limit
            self._rate_limiter.wait()

            try:
                response = _HTTP_CLIENT.request(
                    method=method,
                    url=url,
                    headers=self.headers,
                    json=json_data,
                    params=params,
                    timeout=self._timeout,
                )

                status_code = response.status_code

                # Success
                if 200 <= status_code < 300:
                    return response.json()

                # Parse error response
                try:
                    response_data = response.json()
                except (ValueError, KeyError):
                    response_data = {"message": response.text or "Unknown error"}

                # Non-retryable errors - raise immediately
                if status_code in NON_RETRYABLE_STATUS_CODES:
                    raise error_from_response(response_data, status_code)

                # Rate limit - special handling
                if status_code == 429:
                    retry_after = self._get_retry_after(response)
                    self._rate_limiter.handle_429(retry_after)

                    if attempt < self._max_retries:
                        logger.warning(
                            f"Rate limited (429), retry {attempt + 1}/{self._max_retries}"
                        )
                        continue

                    raise RateLimitError(
                        message="Rate limit exceeded after retries",
                        retry_after=int(retry_after) if retry_after else None,
                        request_id=response_data.get("request_id"),
                    )

                # Server errors - retry with exponential backoff
                if status_code in {502, 503, 504}:
                    if attempt < self._max_retries:
                        backoff = self._base_backoff * (2 ** attempt)
                        logger.warning(
                            f"Server error ({status_code}), retry {attempt + 1}/{self._max_retries} "
                            f"after {backoff}s"
                        )
                        time.sleep(backoff)
                        continue

                    raise ServerError(
                        message=response_data.get("message", "Server error"),
                        status_code=status_code,
                        request_id=response_data.get("request_id"),
                    )

                # Other errors - don't retry
                raise error_from_response(response_data, status_code)

            except (ConnectionError, TimeoutError) as e:
                last_exception = e
                if attempt < self._max_retries:
                    backoff = self._base_backoff * (2 ** attempt)
                    logger.warning(
                        f"Connection error, retry {attempt + 1}/{self._max_retries} "
                        f"after {backoff}s: {e}"
                    )
                    time.sleep(backoff)
                    continue
                raise ServerError(
                    message=f"Connection failed after retries: {e}",
                    status_code=0,
                )

        # Should not reach here, but handle edge case
        if last_exception:
            raise ServerError(
                message=f"Request failed after retries: {last_exception}",
                status_code=0,
            )
        raise ServerError(message="Request failed", status_code=0)

    def _get_retry_after(self, response) -> Optional[float]:
        """
        Extract Retry-After value from response headers.

        Args:
            response: HTTP response object.

        Returns:
            Retry-After value in seconds, or None if not present.
        """
        retry_after = response.headers.get("Retry-After")
        if retry_after:
            try:
                return float(retry_after)
            except ValueError:
                logger.warning(f"Invalid Retry-After header: {retry_after}")
        return None

    def get(
        self,
        endpoint: str,
        params: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        """
        Make a GET request to the Notion API.

        Args:
            endpoint: API endpoint (relative to base URL).
            params: Query parameters.

        Returns:
            Parsed JSON response.
        """
        return self._request("GET", endpoint, params=params)

    def post(
        self,
        endpoint: str,
        json_data: Optional[Dict[str, Any]] = None,
        params: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        """
        Make a POST request to the Notion API.

        Args:
            endpoint: API endpoint (relative to base URL).
            json_data: JSON body.
            params: Query parameters.

        Returns:
            Parsed JSON response.
        """
        return self._request("POST", endpoint, json_data=json_data, params=params)

    def patch(
        self,
        endpoint: str,
        json_data: Optional[Dict[str, Any]] = None,
        params: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        """
        Make a PATCH request to the Notion API.

        Args:
            endpoint: API endpoint (relative to base URL).
            json_data: JSON body.
            params: Query parameters.

        Returns:
            Parsed JSON response.
        """
        return self._request("PATCH", endpoint, json_data=json_data, params=params)

    def delete(
        self,
        endpoint: str,
        params: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        """
        Make a DELETE request to the Notion API.

        Args:
            endpoint: API endpoint (relative to base URL).
            params: Query parameters.

        Returns:
            Parsed JSON response.
        """
        return self._request("DELETE", endpoint, params=params)


def paginate(get_page: Callable[[Optional[str]], Dict[str, Any]]) -> Iterator[Dict[str, Any]]:
    """
    Generic pagination helper using callback pattern.

    This function handles pagination for both GET requests (where cursor is in URL)
    and POST requests (where cursor is in request body). The caller provides a
    function that fetches a single page given an optional cursor.

    Args:
        get_page: Callable that takes an optional cursor string and returns
                  a page response dict with 'results', 'has_more', and 'next_cursor'.

    Yields:
        Individual items from the 'results' array of each page.

    Example:
        # For GET requests:
        def fetch_page(cursor):
            params = {"page_size": 100}
            if cursor:
                params["start_cursor"] = cursor
            return client.get("databases/abc/query", params=params)

        for item in paginate(fetch_page):
            print(item)

        # For POST requests:
        def fetch_page(cursor):
            body = {"page_size": 100}
            if cursor:
                body["start_cursor"] = cursor
            return client.post("databases/abc/query", json_data=body)

        for item in paginate(fetch_page):
            print(item)
    """
    cursor: Optional[str] = None

    while True:
        response = get_page(cursor)

        for item in response.get("results", []):
            yield item

        if not response.get("has_more"):
            break

        cursor = response.get("next_cursor")
