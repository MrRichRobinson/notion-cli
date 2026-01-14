"""
Unified output formatting for Notion CLI commands.

Provides OutputHandler class for consistent output across all commands,
supporting JSON, JSONL, and table formats.
"""

from __future__ import annotations

import json
import sys
from typing import Optional, TextIO


class OutputHandler:
    """
    Unified output formatting.

    Formats:
    - json: Single JSON array (for programmatic use)
    - jsonl: One JSON object per line (streaming, pipeable)
    - table: Human-readable table

    Example:
        output = OutputHandler('table')
        output.set_headers(['Type', 'Title', 'ID'])

        for item in results:
            output.add(
                raw=item,
                row={'Type': 'Page', 'Title': item['title'], 'ID': item['id']}
            )

        output.finish()
    """

    def __init__(self, format: str, stream: Optional[TextIO] = None):
        """
        Initialize the output handler.

        Args:
            format: Output format ('json', 'jsonl', or 'table')
            stream: Output stream (defaults to sys.stdout)
        """
        self.format = format
        self.stream = stream or sys.stdout
        self._items: list[tuple[dict, dict]] = []
        self._headers: Optional[list[str]] = None

    def set_headers(self, headers: list[str]) -> None:
        """Set column headers for table output."""
        self._headers = headers

    def add(self, raw: dict, row: Optional[dict] = None) -> None:
        """
        Add an item to output.

        Args:
            raw: Full object (used for json/jsonl)
            row: Table row dict (used for table format; defaults to raw)
        """
        if self.format == 'jsonl':
            print(json.dumps(raw), file=self.stream)
        else:
            self._items.append((raw, row or raw))

    def finish(self) -> None:
        """Finalize and flush output."""
        if self.format == 'json':
            items = [raw for raw, _ in self._items]
            print(json.dumps(items, indent=2), file=self.stream)

        elif self.format == 'table':
            rows = [row for _, row in self._items]
            self._print_table(rows)

    def _print_table(self, rows: list[dict]) -> None:
        """Print rows as a formatted table."""
        if not rows:
            print("No results.", file=self.stream)
            return

        headers = self._headers or list(rows[0].keys())

        # Calculate column widths
        widths = {h: len(str(h)) for h in headers}
        for row in rows:
            for h in headers:
                widths[h] = max(widths[h], len(str(row.get(h, ''))))

        # Cap widths for readability
        max_width = 50
        widths = {h: min(w, max_width) for h, w in widths.items()}

        def truncate(s: str, w: int) -> str:
            s = str(s)
            return s[:w-1] + '\u2026' if len(s) > w else s.ljust(w)

        header_line = ' \u2502 '.join(truncate(h, widths[h]) for h in headers)
        separator = '\u2500\u253c\u2500'.join('\u2500' * widths[h] for h in headers)

        print(header_line, file=self.stream)
        print(separator, file=self.stream)

        for row in rows:
            line = ' \u2502 '.join(truncate(str(row.get(h, '')), widths[h]) for h in headers)
            print(line, file=self.stream)
