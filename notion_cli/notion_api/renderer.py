"""
Block rendering for Notion CLI.

Provides BlockRenderer class for converting Notion blocks to human-readable text.
Handles list numbering, indentation, and various block types correctly.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Optional


@dataclass
class BlockRenderer:
    """
    Stateful block renderer that tracks list context.

    Handles:
    - Correct numbered list indexing
    - Proper indentation
    - Various block types

    Example:
        renderer = BlockRenderer()
        for block, depth in paginate_blocks(client, page_id, recursive=True):
            line = renderer.render(block, depth)
            if line is not None:
                print(line)
    """

    # Track numbered list counters per depth level
    list_counters: dict = field(default_factory=dict)
    last_type: str = ""
    last_depth: int = 0

    def render(self, block: dict, depth: int = 0) -> Optional[str]:
        """
        Render a block to text.

        Args:
            block: Block object from API (raw dict)
            depth: Nesting depth (0 = top level)

        Returns:
            Rendered string, or None if block should be skipped
        """
        block_type = block.get('type', '')
        content = block.get(block_type, {})
        indent = "  " * depth

        # Reset all numbered list counters when exiting numbered lists entirely
        if self.last_type == 'numbered_list_item' and block_type != 'numbered_list_item':
            self.list_counters.clear()

        # Reset counter for deeper depths when going into nested numbered lists
        # (only reset if going deeper, not when returning to a shallower depth)
        if block_type == 'numbered_list_item':
            if self.last_type != 'numbered_list_item':
                # Starting a fresh numbered list - reset all counters
                self.list_counters.clear()
            elif depth > self.last_depth:
                # Going deeper - reset the counter for this new depth
                self.list_counters[depth] = 0

        self.last_type = block_type
        self.last_depth = depth

        # Dispatch to type-specific renderer
        renderer = getattr(self, f'_render_{block_type}', None)
        if renderer:
            return renderer(content, indent, depth)

        # Fallback for unknown types
        return f"{indent}[{block_type}]"

    def _extract_text(self, rich_text: list) -> str:
        """Extract plain text from rich_text array."""
        return ''.join(item.get('plain_text', '') for item in rich_text)

    # --- Block type renderers ---

    def _render_paragraph(self, content: dict, indent: str, depth: int) -> str:
        text = self._extract_text(content.get('rich_text', []))
        return f"{indent}{text}" if text else ""

    def _render_heading_1(self, content: dict, indent: str, depth: int) -> str:
        text = self._extract_text(content.get('rich_text', []))
        return f"{indent}# {text}"

    def _render_heading_2(self, content: dict, indent: str, depth: int) -> str:
        text = self._extract_text(content.get('rich_text', []))
        return f"{indent}## {text}"

    def _render_heading_3(self, content: dict, indent: str, depth: int) -> str:
        text = self._extract_text(content.get('rich_text', []))
        return f"{indent}### {text}"

    def _render_bulleted_list_item(self, content: dict, indent: str, depth: int) -> str:
        text = self._extract_text(content.get('rich_text', []))
        return f"{indent}\u2022 {text}"

    def _render_numbered_list_item(self, content: dict, indent: str, depth: int) -> str:
        # Increment and get counter for this depth
        self.list_counters[depth] = self.list_counters.get(depth, 0) + 1
        num = self.list_counters[depth]
        text = self._extract_text(content.get('rich_text', []))
        return f"{indent}{num}. {text}"

    def _render_to_do(self, content: dict, indent: str, depth: int) -> str:
        checked = content.get('checked', False)
        checkbox = "\u2611" if checked else "\u2610"
        text = self._extract_text(content.get('rich_text', []))
        return f"{indent}{checkbox} {text}"

    def _render_code(self, content: dict, indent: str, depth: int) -> str:
        lang = content.get('language', '')
        code = self._extract_text(content.get('rich_text', []))
        # Code blocks: fence at indent level, content indented within
        lines = code.split('\n')
        indented_code = '\n'.join(f"{indent}  {line}" for line in lines)
        return f"{indent}```{lang}\n{indented_code}\n{indent}```"

    def _render_quote(self, content: dict, indent: str, depth: int) -> str:
        text = self._extract_text(content.get('rich_text', []))
        lines = text.split('\n')
        return '\n'.join(f"{indent}> {line}" for line in lines)

    def _render_callout(self, content: dict, indent: str, depth: int) -> str:
        icon = content.get('icon', {})
        emoji = icon.get('emoji', '\U0001f4a1') if icon.get('type') == 'emoji' else '\U0001f4a1'
        text = self._extract_text(content.get('rich_text', []))
        return f"{indent}{emoji} {text}"

    def _render_divider(self, content: dict, indent: str, depth: int) -> str:
        return f"{indent}---"

    def _render_toggle(self, content: dict, indent: str, depth: int) -> str:
        text = self._extract_text(content.get('rich_text', []))
        return f"{indent}\u25b8 {text}"

    def _render_child_page(self, content: dict, indent: str, depth: int) -> str:
        title = content.get('title', 'Untitled')
        return f"{indent}\U0001f4c4 {title}"

    def _render_child_database(self, content: dict, indent: str, depth: int) -> str:
        title = content.get('title', 'Untitled')
        return f"{indent}\U0001f5c3\ufe0f {title}"

    def _render_image(self, content: dict, indent: str, depth: int) -> str:
        img_type = content.get('type', 'external')
        img_data = content.get(img_type, {})
        url = img_data.get('url', '')
        caption = self._extract_text(content.get('caption', []))
        caption_str = f" ({caption})" if caption else ""
        return f"{indent}\U0001f5bc\ufe0f {url}{caption_str}"

    def _render_file(self, content: dict, indent: str, depth: int) -> str:
        file_type = content.get('type', 'external')
        file_data = content.get(file_type, {})
        url = file_data.get('url', '')
        caption = self._extract_text(content.get('caption', []))
        caption_str = f" ({caption})" if caption else ""
        return f"{indent}\U0001f4ce {url}{caption_str}"

    def _render_bookmark(self, content: dict, indent: str, depth: int) -> str:
        url = content.get('url', '')
        caption = self._extract_text(content.get('caption', []))
        caption_str = f" - {caption}" if caption else ""
        return f"{indent}\U0001f516 {url}{caption_str}"

    def _render_link_to_page(self, content: dict, indent: str, depth: int) -> str:
        target_id = content.get('page_id') or content.get('database_id', '')
        return f"{indent}\u2197\ufe0f Link: {target_id}"

    def _render_table(self, content: dict, indent: str, depth: int) -> str:
        width = content.get('table_width', '?')
        return f"{indent}[Table: {width} columns]"

    def _render_table_row(self, content: dict, indent: str, depth: int) -> str:
        cells = content.get('cells', [])
        cell_texts = [self._extract_text(cell) for cell in cells]
        return f"{indent}\u2502 {' \u2502 '.join(cell_texts)} \u2502"

    def _render_column_list(self, content: dict, indent: str, depth: int) -> Optional[str]:
        return None  # Skip - children rendered separately

    def _render_column(self, content: dict, indent: str, depth: int) -> Optional[str]:
        return None  # Skip - children rendered separately

    def _render_equation(self, content: dict, indent: str, depth: int) -> str:
        expr = content.get('expression', '')
        return f"{indent}$$ {expr} $$"

    def _render_breadcrumb(self, content: dict, indent: str, depth: int) -> str:
        return f"{indent}[Breadcrumb]"

    def _render_table_of_contents(self, content: dict, indent: str, depth: int) -> str:
        return f"{indent}[Table of Contents]"

    def _render_synced_block(self, content: dict, indent: str, depth: int) -> str:
        return f"{indent}[Synced Block]"

    def _render_template(self, content: dict, indent: str, depth: int) -> str:
        text = self._extract_text(content.get('rich_text', []))
        return f"{indent}[Template: {text}]"

    def _render_link_preview(self, content: dict, indent: str, depth: int) -> str:
        url = content.get('url', '')
        return f"{indent}\U0001f517 {url}"

    def _render_embed(self, content: dict, indent: str, depth: int) -> str:
        url = content.get('url', '')
        return f"{indent}[Embed: {url}]"

    def _render_video(self, content: dict, indent: str, depth: int) -> str:
        video_type = content.get('type', 'external')
        video_data = content.get(video_type, {})
        url = video_data.get('url', '')
        return f"{indent}\U0001f3ac {url}"

    def _render_audio(self, content: dict, indent: str, depth: int) -> str:
        audio_type = content.get('type', 'external')
        audio_data = content.get(audio_type, {})
        url = audio_data.get('url', '')
        return f"{indent}\U0001f50a {url}"

    def _render_pdf(self, content: dict, indent: str, depth: int) -> str:
        pdf_type = content.get('type', 'external')
        pdf_data = content.get(pdf_type, {})
        url = pdf_data.get('url', '')
        return f"{indent}\U0001f4d1 {url}"
