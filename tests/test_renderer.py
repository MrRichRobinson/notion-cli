"""
Tests for notion_cli.notion_api.renderer module.
"""

import pytest

from notion_cli.notion_api.renderer import BlockRenderer


class TestBlockRenderer:
    """Tests for the BlockRenderer class."""

    def test_paragraph(self):
        """Test rendering of paragraph block."""
        renderer = BlockRenderer()
        block = {
            "type": "paragraph",
            "paragraph": {
                "rich_text": [{"plain_text": "Hello, world!"}]
            }
        }
        result = renderer.render(block, depth=0)
        assert result == "Hello, world!"

    def test_paragraph_empty(self):
        """Test rendering of empty paragraph."""
        renderer = BlockRenderer()
        block = {
            "type": "paragraph",
            "paragraph": {"rich_text": []}
        }
        result = renderer.render(block, depth=0)
        assert result == ""

    def test_heading_1(self):
        """Test rendering of heading_1 block."""
        renderer = BlockRenderer()
        block = {
            "type": "heading_1",
            "heading_1": {
                "rich_text": [{"plain_text": "Main Title"}]
            }
        }
        result = renderer.render(block, depth=0)
        assert result == "# Main Title"

    def test_heading_2(self):
        """Test rendering of heading_2 block."""
        renderer = BlockRenderer()
        block = {
            "type": "heading_2",
            "heading_2": {
                "rich_text": [{"plain_text": "Section Title"}]
            }
        }
        result = renderer.render(block, depth=0)
        assert result == "## Section Title"

    def test_heading_3(self):
        """Test rendering of heading_3 block."""
        renderer = BlockRenderer()
        block = {
            "type": "heading_3",
            "heading_3": {
                "rich_text": [{"plain_text": "Subsection"}]
            }
        }
        result = renderer.render(block, depth=0)
        assert result == "### Subsection"

    def test_bulleted_list_item(self):
        """Test rendering of bulleted list item."""
        renderer = BlockRenderer()
        block = {
            "type": "bulleted_list_item",
            "bulleted_list_item": {
                "rich_text": [{"plain_text": "First item"}]
            }
        }
        result = renderer.render(block, depth=0)
        assert result == "\u2022 First item"

    def test_numbered_list_increments(self):
        """Test that numbered list items increment correctly."""
        renderer = BlockRenderer()
        blocks = [
            {"type": "numbered_list_item", "numbered_list_item": {"rich_text": [{"plain_text": "First"}]}},
            {"type": "numbered_list_item", "numbered_list_item": {"rich_text": [{"plain_text": "Second"}]}},
            {"type": "numbered_list_item", "numbered_list_item": {"rich_text": [{"plain_text": "Third"}]}},
        ]
        results = [renderer.render(b, 0) for b in blocks]
        assert results == ["1. First", "2. Second", "3. Third"]

    def test_numbered_list_resets_after_other_block(self):
        """Test that numbered list counter resets after non-list block."""
        renderer = BlockRenderer()
        blocks = [
            {"type": "numbered_list_item", "numbered_list_item": {"rich_text": [{"plain_text": "First"}]}},
            {"type": "numbered_list_item", "numbered_list_item": {"rich_text": [{"plain_text": "Second"}]}},
            {"type": "paragraph", "paragraph": {"rich_text": [{"plain_text": "Break"}]}},
            {"type": "numbered_list_item", "numbered_list_item": {"rich_text": [{"plain_text": "New First"}]}},
        ]
        results = [renderer.render(b, 0) for b in blocks]
        assert results == ["1. First", "2. Second", "Break", "1. New First"]

    def test_numbered_list_nested_depth(self):
        """Test that numbered list tracks counters per depth level."""
        renderer = BlockRenderer()
        blocks = [
            ({"type": "numbered_list_item", "numbered_list_item": {"rich_text": [{"plain_text": "One"}]}}, 0),
            ({"type": "numbered_list_item", "numbered_list_item": {"rich_text": [{"plain_text": "Nested One"}]}}, 1),
            ({"type": "numbered_list_item", "numbered_list_item": {"rich_text": [{"plain_text": "Nested Two"}]}}, 1),
            ({"type": "numbered_list_item", "numbered_list_item": {"rich_text": [{"plain_text": "Two"}]}}, 0),
        ]
        results = [renderer.render(b, d) for b, d in blocks]
        assert results == ["1. One", "  1. Nested One", "  2. Nested Two", "2. Two"]

    def test_to_do_checked(self):
        """Test rendering of checked to-do item."""
        renderer = BlockRenderer()
        block = {
            "type": "to_do",
            "to_do": {
                "rich_text": [{"plain_text": "Done task"}],
                "checked": True
            }
        }
        result = renderer.render(block, depth=0)
        assert result == "\u2611 Done task"

    def test_to_do_unchecked(self):
        """Test rendering of unchecked to-do item."""
        renderer = BlockRenderer()
        block = {
            "type": "to_do",
            "to_do": {
                "rich_text": [{"plain_text": "Pending task"}],
                "checked": False
            }
        }
        result = renderer.render(block, depth=0)
        assert result == "\u2610 Pending task"

    def test_code_block(self):
        """Test rendering of code block."""
        renderer = BlockRenderer()
        block = {
            "type": "code",
            "code": {
                "rich_text": [{"plain_text": "print('hello')"}],
                "language": "python"
            }
        }
        result = renderer.render(block, depth=0)
        assert "```python" in result
        assert "print('hello')" in result
        assert result.endswith("```")

    def test_code_block_multiline(self):
        """Test rendering of multiline code block."""
        renderer = BlockRenderer()
        block = {
            "type": "code",
            "code": {
                "rich_text": [{"plain_text": "line1\nline2\nline3"}],
                "language": "javascript"
            }
        }
        result = renderer.render(block, depth=0)
        lines = result.split("\n")
        assert lines[0] == "```javascript"
        assert "line1" in result
        assert "line2" in result
        assert "line3" in result

    def test_quote(self):
        """Test rendering of quote block."""
        renderer = BlockRenderer()
        block = {
            "type": "quote",
            "quote": {
                "rich_text": [{"plain_text": "A wise saying"}]
            }
        }
        result = renderer.render(block, depth=0)
        assert result == "> A wise saying"

    def test_callout_with_emoji(self):
        """Test rendering of callout with emoji icon."""
        renderer = BlockRenderer()
        block = {
            "type": "callout",
            "callout": {
                "rich_text": [{"plain_text": "Important note"}],
                "icon": {"type": "emoji", "emoji": "\u26a0\ufe0f"}
            }
        }
        result = renderer.render(block, depth=0)
        assert "\u26a0\ufe0f" in result
        assert "Important note" in result

    def test_divider(self):
        """Test rendering of divider block."""
        renderer = BlockRenderer()
        block = {"type": "divider", "divider": {}}
        result = renderer.render(block, depth=0)
        assert result == "---"

    def test_toggle(self):
        """Test rendering of toggle block."""
        renderer = BlockRenderer()
        block = {
            "type": "toggle",
            "toggle": {
                "rich_text": [{"plain_text": "Click to expand"}]
            }
        }
        result = renderer.render(block, depth=0)
        assert "\u25b8" in result
        assert "Click to expand" in result

    def test_child_page(self):
        """Test rendering of child_page block."""
        renderer = BlockRenderer()
        block = {
            "type": "child_page",
            "child_page": {"title": "Subpage Title"}
        }
        result = renderer.render(block, depth=0)
        assert "\U0001f4c4" in result  # page icon
        assert "Subpage Title" in result

    def test_bookmark(self):
        """Test rendering of bookmark block."""
        renderer = BlockRenderer()
        block = {
            "type": "bookmark",
            "bookmark": {
                "url": "https://example.com",
                "caption": []
            }
        }
        result = renderer.render(block, depth=0)
        assert "\U0001f516" in result
        assert "https://example.com" in result

    def test_indentation(self):
        """Test proper indentation at different depths."""
        renderer = BlockRenderer()
        block = {
            "type": "paragraph",
            "paragraph": {"rich_text": [{"plain_text": "Indented"}]}
        }
        result = renderer.render(block, depth=2)
        assert result == "    Indented"

    def test_unknown_block_type(self):
        """Test fallback for unknown block types."""
        renderer = BlockRenderer()
        block = {
            "type": "unknown_type",
            "unknown_type": {}
        }
        result = renderer.render(block, depth=0)
        assert result == "[unknown_type]"

    def test_column_list_returns_none(self):
        """Test that column_list returns None (skipped)."""
        renderer = BlockRenderer()
        block = {"type": "column_list", "column_list": {}}
        result = renderer.render(block, depth=0)
        assert result is None

    def test_column_returns_none(self):
        """Test that column returns None (skipped)."""
        renderer = BlockRenderer()
        block = {"type": "column", "column": {}}
        result = renderer.render(block, depth=0)
        assert result is None

    def test_table(self):
        """Test rendering of table block."""
        renderer = BlockRenderer()
        block = {
            "type": "table",
            "table": {"table_width": 3}
        }
        result = renderer.render(block, depth=0)
        assert "[Table: 3 columns]" in result

    def test_table_row(self):
        """Test rendering of table_row block."""
        renderer = BlockRenderer()
        block = {
            "type": "table_row",
            "table_row": {
                "cells": [
                    [{"plain_text": "Cell 1"}],
                    [{"plain_text": "Cell 2"}],
                ]
            }
        }
        result = renderer.render(block, depth=0)
        assert "Cell 1" in result
        assert "Cell 2" in result
        assert "\u2502" in result

    def test_equation(self):
        """Test rendering of equation block."""
        renderer = BlockRenderer()
        block = {
            "type": "equation",
            "equation": {"expression": "E = mc^2"}
        }
        result = renderer.render(block, depth=0)
        assert "$$ E = mc^2 $$" in result

    def test_rich_text_concatenation(self):
        """Test that multiple rich_text items are concatenated."""
        renderer = BlockRenderer()
        block = {
            "type": "paragraph",
            "paragraph": {
                "rich_text": [
                    {"plain_text": "Hello, "},
                    {"plain_text": "world"},
                    {"plain_text": "!"}
                ]
            }
        }
        result = renderer.render(block, depth=0)
        assert result == "Hello, world!"


class TestBlockRendererStatefulBehavior:
    """Tests for stateful behavior of BlockRenderer."""

    def test_fresh_renderer_starts_count_at_1(self):
        """Test that a fresh renderer starts numbered lists at 1."""
        renderer = BlockRenderer()
        block = {
            "type": "numbered_list_item",
            "numbered_list_item": {"rich_text": [{"plain_text": "First"}]}
        }
        result = renderer.render(block, depth=0)
        assert result == "1. First"

    def test_renderer_preserves_state_across_calls(self):
        """Test that renderer preserves state across render calls."""
        renderer = BlockRenderer()
        block1 = {"type": "numbered_list_item", "numbered_list_item": {"rich_text": [{"plain_text": "A"}]}}
        block2 = {"type": "numbered_list_item", "numbered_list_item": {"rich_text": [{"plain_text": "B"}]}}

        result1 = renderer.render(block1, depth=0)
        result2 = renderer.render(block2, depth=0)

        assert result1 == "1. A"
        assert result2 == "2. B"

    def test_separate_renderers_are_independent(self):
        """Test that separate renderer instances are independent."""
        renderer1 = BlockRenderer()
        renderer2 = BlockRenderer()

        block = {"type": "numbered_list_item", "numbered_list_item": {"rich_text": [{"plain_text": "Item"}]}}

        renderer1.render(block, depth=0)
        renderer1.render(block, depth=0)

        # renderer2 should start fresh
        result = renderer2.render(block, depth=0)
        assert result == "1. Item"
