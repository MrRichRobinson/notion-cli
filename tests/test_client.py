"""
Tests for HTTP client module.
"""

import logging
import time
import pytest
from unittest.mock import MagicMock, patch, call

from notion_cli.notion_api.client import (
    NotionClient,
    RateLimiter,
    paginate,
    BASE_URL,
)
from notion_cli.notion_api.config import API_VERSION
from notion_cli.notion_api.errors import (
    AuthenticationError,
    PermissionError,
    RateLimitError,
    ServerError,
    ValidationError,
)


class TestRequiredHeaders:
    """Tests for required HTTP headers."""

    def test_required_headers(self, mock_env_api_key):
        """All 3 required headers are present and correctly formatted."""
        client = NotionClient()
        headers = client.headers

        # Check Authorization header
        assert "Authorization" in headers
        assert headers["Authorization"] == f"Bearer {mock_env_api_key}"

        # Check Notion-Version header
        assert "Notion-Version" in headers
        assert headers["Notion-Version"] == API_VERSION

        # Check Content-Type header
        assert "Content-Type" in headers
        assert headers["Content-Type"] == "application/json"

    def test_custom_api_version(self, mock_env_api_key):
        """Custom API version is used when provided."""
        custom_version = "2024-01-01"
        client = NotionClient(api_version=custom_version)

        assert client.headers["Notion-Version"] == custom_version


class TestRateLimiterMonotonic:
    """Tests for rate limiter using monotonic time."""

    def test_rate_limit_monotonic(self):
        """Rate limiter uses monotonic time, not fixed sleep."""
        limiter = RateLimiter(requests_per_second=10.0)  # 100ms interval

        with patch("notion_cli.notion_api.client.time.monotonic") as mock_monotonic:
            with patch("notion_cli.notion_api.client.time.sleep") as mock_sleep:
                # First call - no wait needed
                mock_monotonic.return_value = 0.0
                limiter.wait()

                # No sleep should have occurred on first call
                mock_sleep.assert_not_called()

                # Second call immediately after - should sleep
                mock_monotonic.return_value = 0.05  # 50ms later
                limiter.wait()

                # Should sleep for remaining ~50ms
                mock_sleep.assert_called_once()
                sleep_time = mock_sleep.call_args[0][0]
                assert 0.04 < sleep_time < 0.06  # ~50ms

    def test_rate_limit_no_sleep_if_slow_request(self):
        """No sleep if enough time has passed (slow request doesn't penalize)."""
        limiter = RateLimiter(requests_per_second=10.0)  # 100ms interval

        with patch("notion_cli.notion_api.client.time.monotonic") as mock_monotonic:
            with patch("notion_cli.notion_api.client.time.sleep") as mock_sleep:
                # First call
                mock_monotonic.return_value = 0.0
                limiter.wait()

                # Second call after long delay (slow request)
                mock_monotonic.return_value = 1.0  # 1 second later
                limiter.wait()

                # No sleep should have occurred - we're past the interval
                mock_sleep.assert_not_called()

    def test_rate_limit_min_interval(self):
        """Min interval is calculated correctly from requests_per_second."""
        limiter_fast = RateLimiter(requests_per_second=10.0)
        assert limiter_fast.min_interval == 0.1

        limiter_slow = RateLimiter(requests_per_second=1.0)
        assert limiter_slow.min_interval == 1.0

        limiter_default = RateLimiter(requests_per_second=3.0)
        assert abs(limiter_default.min_interval - 0.333333) < 0.001


class TestRetryOn429:
    """Tests for retry behavior on 429 rate limit responses."""

    def test_retry_on_429(self, mock_env_api_key):
        """Respects Retry-After header on 429 response."""
        client = NotionClient(max_retries=3)

        mock_response_429 = MagicMock()
        mock_response_429.status_code = 429
        mock_response_429.json.return_value = {"message": "Rate limited"}
        mock_response_429.headers = {"Retry-After": "2"}

        mock_response_200 = MagicMock()
        mock_response_200.status_code = 200
        mock_response_200.json.return_value = {"success": True}

        with patch("notion_cli.notion_api.client._HTTP_CLIENT.request") as mock_request:
            with patch("notion_cli.notion_api.client.time.sleep"):
                with patch("notion_cli.notion_api.client.time.monotonic") as mock_monotonic:
                    # Simulate time progression
                    time_values = [0.0, 0.1, 2.1, 2.2, 4.2, 4.3]
                    mock_monotonic.side_effect = time_values

                    # First call returns 429, second returns 200
                    mock_request.side_effect = [mock_response_429, mock_response_200]

                    result = client.get("test")

                    assert result == {"success": True}
                    assert mock_request.call_count == 2

    def test_retry_on_429_uses_retry_after(self, mock_env_api_key):
        """Rate limiter's handle_429 updates next_allowed_time with Retry-After."""
        limiter = RateLimiter(requests_per_second=10.0)

        with patch("notion_cli.notion_api.client.time.monotonic") as mock_monotonic:
            mock_monotonic.return_value = 10.0

            limiter.handle_429(retry_after=5.0)

            # Next allowed time should be current time + retry_after
            assert limiter._next_allowed_time == 15.0

    def test_429_exhausts_retries(self, mock_env_api_key):
        """RateLimitError raised when retries exhausted on 429."""
        client = NotionClient(max_retries=2)

        mock_response = MagicMock()
        mock_response.status_code = 429
        mock_response.json.return_value = {
            "message": "Rate limited",
            "request_id": "req-123",
        }
        mock_response.headers = {"Retry-After": "1"}

        with patch("notion_cli.notion_api.client._HTTP_CLIENT.request") as mock_request:
            with patch("notion_cli.notion_api.client.time.sleep"):
                with patch("notion_cli.notion_api.client.time.monotonic", return_value=0.0):
                    mock_request.return_value = mock_response

                    with pytest.raises(RateLimitError) as exc_info:
                        client.get("test")

                    assert mock_request.call_count == 3  # Initial + 2 retries
                    assert "Rate limit exceeded" in str(exc_info.value)


class TestRetryOnServerErrors:
    """Tests for retry behavior on 502/503/504 server errors."""

    @pytest.mark.parametrize("status_code", [502, 503, 504])
    def test_retry_on_502_503_504(self, mock_env_api_key, status_code):
        """Retries server errors with exponential backoff."""
        client = NotionClient(max_retries=3, base_backoff=0.1)

        mock_response_error = MagicMock()
        mock_response_error.status_code = status_code
        mock_response_error.json.return_value = {"message": "Server error"}
        mock_response_error.headers = {}

        mock_response_200 = MagicMock()
        mock_response_200.status_code = 200
        mock_response_200.json.return_value = {"success": True}

        # Use incrementing monotonic time to avoid rate limiter sleeps
        monotonic_counter = [0.0]

        def mock_monotonic():
            result = monotonic_counter[0]
            monotonic_counter[0] += 1.0  # Increment by 1s each call
            return result

        with patch("notion_cli.notion_api.client._HTTP_CLIENT.request") as mock_request:
            with patch("notion_cli.notion_api.client.time.sleep") as mock_sleep:
                with patch("notion_cli.notion_api.client.time.monotonic", side_effect=mock_monotonic):
                    mock_request.side_effect = [
                        mock_response_error,
                        mock_response_error,
                        mock_response_200,
                    ]

                    result = client.get("test")

                    assert result == {"success": True}
                    assert mock_request.call_count == 3

                    # Check exponential backoff was used
                    sleep_calls = [c[0][0] for c in mock_sleep.call_args_list]
                    # First retry: 0.1s, second retry: 0.2s
                    assert len(sleep_calls) >= 2
                    assert 0.09 < sleep_calls[0] < 0.11  # ~0.1s
                    assert 0.19 < sleep_calls[1] < 0.21  # ~0.2s

    def test_server_error_exhausts_retries(self, mock_env_api_key):
        """ServerError raised when retries exhausted on 5xx."""
        client = NotionClient(max_retries=2)

        mock_response = MagicMock()
        mock_response.status_code = 503
        mock_response.json.return_value = {
            "message": "Service unavailable",
            "request_id": "req-456",
        }
        mock_response.headers = {}

        with patch("notion_cli.notion_api.client._HTTP_CLIENT.request") as mock_request:
            with patch("notion_cli.notion_api.client.time.sleep"):
                with patch("notion_cli.notion_api.client.time.monotonic", return_value=0.0):
                    mock_request.return_value = mock_response

                    with pytest.raises(ServerError) as exc_info:
                        client.get("test")

                    assert mock_request.call_count == 3  # Initial + 2 retries
                    assert exc_info.value.status_code == 503


class TestNoRetryOnValidationErrors:
    """Tests that validation errors (400) are not retried."""

    def test_no_retry_on_400(self, mock_env_api_key):
        """Validation errors not retried."""
        client = NotionClient(max_retries=3)

        mock_response = MagicMock()
        mock_response.status_code = 400
        mock_response.json.return_value = {
            "message": "Invalid request body",
            "code": "validation_error",
        }
        mock_response.headers = {}

        with patch("notion_cli.notion_api.client._HTTP_CLIENT.request") as mock_request:
            with patch("notion_cli.notion_api.client.time.monotonic", return_value=0.0):
                mock_request.return_value = mock_response

                with pytest.raises(ValidationError) as exc_info:
                    client.post("test", json_data={"bad": "data"})

                # Should only make one request - no retries
                assert mock_request.call_count == 1
                assert "Invalid request" in str(exc_info.value)


class TestNoRetryOnAuthErrors:
    """Tests that auth errors (401, 403) are not retried."""

    def test_no_retry_on_401(self, mock_env_api_key):
        """Authentication errors not retried."""
        client = NotionClient(max_retries=3)

        mock_response = MagicMock()
        mock_response.status_code = 401
        mock_response.json.return_value = {
            "message": "Invalid API key",
            "code": "unauthorized",
        }
        mock_response.headers = {}

        with patch("notion_cli.notion_api.client._HTTP_CLIENT.request") as mock_request:
            with patch("notion_cli.notion_api.client.time.monotonic", return_value=0.0):
                mock_request.return_value = mock_response

                with pytest.raises(AuthenticationError):
                    client.get("test")

                # Should only make one request - no retries
                assert mock_request.call_count == 1

    def test_no_retry_on_403(self, mock_env_api_key):
        """Permission errors not retried."""
        client = NotionClient(max_retries=3)

        mock_response = MagicMock()
        mock_response.status_code = 403
        mock_response.json.return_value = {
            "message": "Not allowed",
            "code": "restricted_resource",
        }
        mock_response.headers = {}

        with patch("notion_cli.notion_api.client._HTTP_CLIENT.request") as mock_request:
            with patch("notion_cli.notion_api.client.time.monotonic", return_value=0.0):
                mock_request.return_value = mock_response

                with pytest.raises(PermissionError):
                    client.get("test")

                # Should only make one request - no retries
                assert mock_request.call_count == 1


class TestPaginationCallbackPattern:
    """Tests for pagination with callback pattern."""

    def test_pagination_callback_pattern(self):
        """Works with GET and POST cursors."""
        # Simulate paginated responses
        page1 = {
            "results": [{"id": "1"}, {"id": "2"}],
            "has_more": True,
            "next_cursor": "cursor-abc",
        }
        page2 = {
            "results": [{"id": "3"}, {"id": "4"}],
            "has_more": True,
            "next_cursor": "cursor-xyz",
        }
        page3 = {
            "results": [{"id": "5"}],
            "has_more": False,
            "next_cursor": None,
        }

        # Mock get_page function that tracks cursor usage
        cursors_received = []

        def mock_get_page(cursor):
            cursors_received.append(cursor)
            if cursor is None:
                return page1
            elif cursor == "cursor-abc":
                return page2
            else:
                return page3

        # Collect all results
        results = list(paginate(mock_get_page))

        # Verify all items were yielded
        assert len(results) == 5
        assert results == [{"id": "1"}, {"id": "2"}, {"id": "3"}, {"id": "4"}, {"id": "5"}]

        # Verify cursors were passed correctly
        assert cursors_received == [None, "cursor-abc", "cursor-xyz"]

    def test_pagination_empty_results(self):
        """Handles empty results gracefully."""

        def mock_get_page(cursor):
            return {"results": [], "has_more": False}

        results = list(paginate(mock_get_page))
        assert results == []

    def test_pagination_single_page(self):
        """Works with single page responses."""

        def mock_get_page(cursor):
            return {
                "results": [{"id": "only"}],
                "has_more": False,
            }

        results = list(paginate(mock_get_page))
        assert results == [{"id": "only"}]

    def test_pagination_with_get_request(self, mock_env_api_key):
        """Integration test: pagination works with GET request pattern."""
        client = NotionClient()

        mock_response_1 = MagicMock()
        mock_response_1.status_code = 200
        mock_response_1.json.return_value = {
            "results": [{"id": "1"}],
            "has_more": True,
            "next_cursor": "next",
        }

        mock_response_2 = MagicMock()
        mock_response_2.status_code = 200
        mock_response_2.json.return_value = {
            "results": [{"id": "2"}],
            "has_more": False,
        }

        with patch("notion_cli.notion_api.client._HTTP_CLIENT.request") as mock_request:
            with patch("notion_cli.notion_api.client.time.monotonic", return_value=0.0):
                mock_request.side_effect = [mock_response_1, mock_response_2]

                def get_page(cursor):
                    params = {"page_size": 100}
                    if cursor:
                        params["start_cursor"] = cursor
                    return client.get("blocks/123/children", params=params)

                results = list(paginate(get_page))

                assert len(results) == 2

    def test_pagination_with_post_request(self, mock_env_api_key):
        """Integration test: pagination works with POST request pattern."""
        client = NotionClient()

        mock_response_1 = MagicMock()
        mock_response_1.status_code = 200
        mock_response_1.json.return_value = {
            "results": [{"id": "a"}],
            "has_more": True,
            "next_cursor": "cursor-post",
        }

        mock_response_2 = MagicMock()
        mock_response_2.status_code = 200
        mock_response_2.json.return_value = {
            "results": [{"id": "b"}],
            "has_more": False,
        }

        with patch("notion_cli.notion_api.client._HTTP_CLIENT.request") as mock_request:
            with patch("notion_cli.notion_api.client.time.monotonic", return_value=0.0):
                mock_request.side_effect = [mock_response_1, mock_response_2]

                def get_page(cursor):
                    body = {"page_size": 100}
                    if cursor:
                        body["start_cursor"] = cursor
                    return client.post("databases/abc/query", json_data=body)

                results = list(paginate(get_page))

                assert len(results) == 2

                # Verify the second request included the cursor in the body
                second_call = mock_request.call_args_list[1]
                assert second_call.kwargs.get("json", {}).get("start_cursor") == "cursor-post"


class TestApiKeyNotLogged:
    """Tests that API key is masked in logs."""

    def test_api_key_not_logged(self, mock_env_api_key, caplog):
        """Verify key is masked when logging."""
        with caplog.at_level(logging.INFO):
            client = NotionClient()

            # Check that full API key is NOT in logs
            assert mock_env_api_key not in caplog.text

            # Check that masked version IS in logs
            # The key starts with "secret_test_key_" so first 4 chars are "secr"
            # and ends with "abcdef" so last 4 chars are "cdef"
            assert "secr...cdef" in caplog.text

    def test_api_key_masked_in_headers(self, mock_env_api_key):
        """Headers contain real key but mask_api_key works correctly."""
        from notion_cli.notion_api.config import mask_api_key

        client = NotionClient()

        # Real key IS in headers (needed for auth)
        assert client.headers["Authorization"] == f"Bearer {mock_env_api_key}"

        # But mask_api_key properly masks it
        masked = mask_api_key(mock_env_api_key)
        assert mock_env_api_key not in masked
        assert "..." in masked


class TestClientMethods:
    """Tests for HTTP method helpers."""

    def test_get_method(self, mock_env_api_key):
        """GET method works correctly."""
        client = NotionClient()

        mock_response = MagicMock()
        mock_response.status_code = 200
        mock_response.json.return_value = {"object": "page"}

        with patch("notion_cli.notion_api.client._HTTP_CLIENT.request") as mock_request:
            with patch("notion_cli.notion_api.client.time.monotonic", return_value=0.0):
                mock_request.return_value = mock_response

                result = client.get("pages/123")

                mock_request.assert_called_once()
                call_kwargs = mock_request.call_args
                assert call_kwargs.kwargs["method"] == "GET"
                assert "pages/123" in call_kwargs.kwargs["url"]

    def test_post_method(self, mock_env_api_key):
        """POST method works correctly."""
        client = NotionClient()

        mock_response = MagicMock()
        mock_response.status_code = 200
        mock_response.json.return_value = {"object": "page"}

        with patch("notion_cli.notion_api.client._HTTP_CLIENT.request") as mock_request:
            with patch("notion_cli.notion_api.client.time.monotonic", return_value=0.0):
                mock_request.return_value = mock_response

                result = client.post("pages", json_data={"parent": {}})

                mock_request.assert_called_once()
                call_kwargs = mock_request.call_args
                assert call_kwargs.kwargs["method"] == "POST"
                assert call_kwargs.kwargs["json"] == {"parent": {}}

    def test_patch_method(self, mock_env_api_key):
        """PATCH method works correctly."""
        client = NotionClient()

        mock_response = MagicMock()
        mock_response.status_code = 200
        mock_response.json.return_value = {"object": "page"}

        with patch("notion_cli.notion_api.client._HTTP_CLIENT.request") as mock_request:
            with patch("notion_cli.notion_api.client.time.monotonic", return_value=0.0):
                mock_request.return_value = mock_response

                result = client.patch("pages/123", json_data={"archived": True})

                mock_request.assert_called_once()
                call_kwargs = mock_request.call_args
                assert call_kwargs.kwargs["method"] == "PATCH"

    def test_delete_method(self, mock_env_api_key):
        """DELETE method works correctly."""
        client = NotionClient()

        mock_response = MagicMock()
        mock_response.status_code = 200
        mock_response.json.return_value = {"object": "block", "archived": True}

        with patch("notion_cli.notion_api.client._HTTP_CLIENT.request") as mock_request:
            with patch("notion_cli.notion_api.client.time.monotonic", return_value=0.0):
                mock_request.return_value = mock_response

                result = client.delete("blocks/456")

                mock_request.assert_called_once()
                call_kwargs = mock_request.call_args
                assert call_kwargs.kwargs["method"] == "DELETE"


class TestConnectionErrors:
    """Tests for connection error handling."""

    def test_retry_on_connection_error(self, mock_env_api_key):
        """Connection errors are retried."""
        client = NotionClient(max_retries=2, base_backoff=0.01)

        mock_response = MagicMock()
        mock_response.status_code = 200
        mock_response.json.return_value = {"success": True}

        with patch("notion_cli.notion_api.client._HTTP_CLIENT.request") as mock_request:
            with patch("notion_cli.notion_api.client.time.sleep"):
                with patch("notion_cli.notion_api.client.time.monotonic", return_value=0.0):
                    mock_request.side_effect = [
                        ConnectionError("Network error"),
                        mock_response,
                    ]

                    result = client.get("test")

                    assert result == {"success": True}
                    assert mock_request.call_count == 2

    def test_connection_error_exhausts_retries(self, mock_env_api_key):
        """ServerError raised when connection retries exhausted."""
        client = NotionClient(max_retries=2, base_backoff=0.01)

        with patch("notion_cli.notion_api.client._HTTP_CLIENT.request") as mock_request:
            with patch("notion_cli.notion_api.client.time.sleep"):
                with patch("notion_cli.notion_api.client.time.monotonic", return_value=0.0):
                    mock_request.side_effect = ConnectionError("Network down")

                    with pytest.raises(ServerError) as exc_info:
                        client.get("test")

                    assert mock_request.call_count == 3
                    assert "Connection failed" in str(exc_info.value)
