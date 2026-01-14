"""
Tests for notion_cli.notion_api.pagination module.
"""

import pytest
from unittest.mock import MagicMock

from notion_cli.notion_api.pagination import paginate_with_limit, paginate_blocks


class TestPaginateWithLimit:
    """Tests for the paginate_with_limit function."""

    def test_single_page_no_limit(self):
        """Test pagination of a single page with no limit."""
        response = {
            "results": [{"id": "1"}, {"id": "2"}, {"id": "3"}],
            "has_more": False,
            "next_cursor": None,
        }

        def fetch_page(cursor):
            assert cursor is None
            return response

        results = list(paginate_with_limit(
            fetch_page,
            lambda r: r["results"],
        ))

        assert len(results) == 3
        assert [r["id"] for r in results] == ["1", "2", "3"]

    def test_multiple_pages(self):
        """Test pagination across multiple pages."""
        page1 = {
            "results": [{"id": "1"}, {"id": "2"}],
            "has_more": True,
            "next_cursor": "cursor_1",
        }
        page2 = {
            "results": [{"id": "3"}, {"id": "4"}],
            "has_more": True,
            "next_cursor": "cursor_2",
        }
        page3 = {
            "results": [{"id": "5"}],
            "has_more": False,
            "next_cursor": None,
        }
        pages = [page1, page2, page3]
        page_index = [0]

        def fetch_page(cursor):
            result = pages[page_index[0]]
            page_index[0] += 1
            return result

        results = list(paginate_with_limit(
            fetch_page,
            lambda r: r["results"],
        ))

        assert len(results) == 5
        assert [r["id"] for r in results] == ["1", "2", "3", "4", "5"]

    def test_limit_within_first_page(self):
        """Test limit that is satisfied within first page."""
        response = {
            "results": [{"id": "1"}, {"id": "2"}, {"id": "3"}],
            "has_more": True,
            "next_cursor": "cursor_1",
        }

        call_count = [0]

        def fetch_page(cursor):
            call_count[0] += 1
            return response

        results = list(paginate_with_limit(
            fetch_page,
            lambda r: r["results"],
            limit=2,
        ))

        assert len(results) == 2
        assert [r["id"] for r in results] == ["1", "2"]
        assert call_count[0] == 1  # Only one page fetched

    def test_limit_across_pages(self):
        """Test limit that spans multiple pages."""
        page1 = {
            "results": [{"id": "1"}, {"id": "2"}],
            "has_more": True,
            "next_cursor": "cursor_1",
        }
        page2 = {
            "results": [{"id": "3"}, {"id": "4"}],
            "has_more": True,
            "next_cursor": "cursor_2",
        }
        pages = [page1, page2]
        page_index = [0]

        def fetch_page(cursor):
            result = pages[page_index[0]]
            page_index[0] += 1
            return result

        results = list(paginate_with_limit(
            fetch_page,
            lambda r: r["results"],
            limit=3,
        ))

        assert len(results) == 3
        assert [r["id"] for r in results] == ["1", "2", "3"]

    def test_limit_zero_returns_nothing(self):
        """Test that limit of 0 returns no results."""
        response = {
            "results": [{"id": "1"}],
            "has_more": False,
        }

        call_count = [0]

        def fetch_page(cursor):
            call_count[0] += 1
            return response

        results = list(paginate_with_limit(
            fetch_page,
            lambda r: r["results"],
            limit=0,
        ))

        assert len(results) == 0

    def test_empty_results(self):
        """Test pagination with empty results."""
        response = {
            "results": [],
            "has_more": False,
        }

        def fetch_page(cursor):
            return response

        results = list(paginate_with_limit(
            fetch_page,
            lambda r: r["results"],
        ))

        assert len(results) == 0

    def test_has_more_false_stops_pagination(self):
        """Test that has_more=False stops pagination."""
        response = {
            "results": [{"id": "1"}],
            "has_more": False,
            "next_cursor": "should_be_ignored",
        }

        call_count = [0]

        def fetch_page(cursor):
            call_count[0] += 1
            return response

        results = list(paginate_with_limit(
            fetch_page,
            lambda r: r["results"],
        ))

        assert len(results) == 1
        assert call_count[0] == 1


class TestPaginateBlocks:
    """Tests for the paginate_blocks function."""

    def test_flat_blocks(self):
        """Test pagination of blocks without children."""
        mock_client = MagicMock()
        mock_client.get.return_value = {
            "results": [
                {"id": "block1", "type": "paragraph", "has_children": False},
                {"id": "block2", "type": "heading_1", "has_children": False},
            ],
            "has_more": False,
        }

        results = list(paginate_blocks(mock_client, "page_id"))

        assert len(results) == 2
        assert results[0] == ({"id": "block1", "type": "paragraph", "has_children": False}, 0)
        assert results[1] == ({"id": "block2", "type": "heading_1", "has_children": False}, 0)

    def test_recursive_blocks(self):
        """Test recursive pagination of nested blocks."""
        mock_client = MagicMock()

        # Define responses for different block IDs
        responses = {
            "blocks/page_id/children": {
                "results": [
                    {"id": "block1", "type": "toggle", "has_children": True},
                    {"id": "block2", "type": "paragraph", "has_children": False},
                ],
                "has_more": False,
            },
            "blocks/block1/children": {
                "results": [
                    {"id": "nested1", "type": "paragraph", "has_children": False},
                ],
                "has_more": False,
            },
        }

        def mock_get(endpoint, params=None):
            return responses.get(endpoint, {"results": [], "has_more": False})

        mock_client.get.side_effect = mock_get

        results = list(paginate_blocks(mock_client, "page_id", recursive=True))

        assert len(results) == 3
        # First block at depth 0
        assert results[0][0]["id"] == "block1"
        assert results[0][1] == 0
        # Nested block at depth 1
        assert results[1][0]["id"] == "nested1"
        assert results[1][1] == 1
        # Second top-level block at depth 0
        assert results[2][0]["id"] == "block2"
        assert results[2][1] == 0

    def test_max_depth_limit(self):
        """Test that max_depth limits recursion."""
        mock_client = MagicMock()

        # Create a deeply nested structure
        responses = {
            "blocks/page_id/children": {
                "results": [{"id": "level0", "type": "toggle", "has_children": True}],
                "has_more": False,
            },
            "blocks/level0/children": {
                "results": [{"id": "level1", "type": "toggle", "has_children": True}],
                "has_more": False,
            },
            "blocks/level1/children": {
                "results": [{"id": "level2", "type": "toggle", "has_children": True}],
                "has_more": False,
            },
            "blocks/level2/children": {
                "results": [{"id": "level3", "type": "paragraph", "has_children": False}],
                "has_more": False,
            },
        }

        def mock_get(endpoint, params=None):
            return responses.get(endpoint, {"results": [], "has_more": False})

        mock_client.get.side_effect = mock_get

        # With max_depth=2, should stop at level2
        results = list(paginate_blocks(mock_client, "page_id", recursive=True, max_depth=2))

        # Should have level0 (depth 0), level1 (depth 1), level2 (depth 2)
        # But NOT level3 because max_depth=2
        depths = [r[1] for r in results]
        assert max(depths) == 2
        assert len(results) == 3

    def test_non_recursive_ignores_children(self):
        """Test that non-recursive mode ignores has_children."""
        mock_client = MagicMock()
        mock_client.get.return_value = {
            "results": [
                {"id": "block1", "type": "toggle", "has_children": True},
            ],
            "has_more": False,
        }

        results = list(paginate_blocks(mock_client, "page_id", recursive=False))

        assert len(results) == 1
        # Only one call should be made (for the top-level blocks)
        assert mock_client.get.call_count == 1
