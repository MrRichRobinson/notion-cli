"""
ID normalization utilities for Notion CLI.

Provides functions to accept flexible ID formats (bare UUID, hyphenated UUID,
Notion URLs) and convert them to the canonical unhyphenated format.
"""

from __future__ import annotations

import re

# Patterns for UUID formats
UUID_BARE = re.compile(r'^[a-f0-9]{32}$', re.IGNORECASE)
UUID_HYPHENATED = re.compile(
    r'^[a-f0-9]{8}-[a-f0-9]{4}-[a-f0-9]{4}-[a-f0-9]{4}-[a-f0-9]{12}$',
    re.IGNORECASE
)


def normalize_id(id_or_url: str) -> str:
    """
    Normalize a Notion ID from various formats.

    Accepts:
    - Hyphenated UUID: 12345678-1234-1234-1234-123456789abc
    - Unhyphenated UUID: 12345678123412341234123456789abc
    - Notion URL: https://notion.so/workspace/Page-Title-12345678...

    Args:
        id_or_url: The ID or URL to normalize.

    Returns:
        Unhyphenated lowercase UUID (Notion's canonical format).

    Raises:
        ValueError: If ID cannot be extracted.
    """
    value = id_or_url.strip()

    # Already bare UUID
    if UUID_BARE.match(value):
        return value.lower()

    # Hyphenated UUID
    if UUID_HYPHENATED.match(value):
        return value.replace('-', '').lower()

    # Try URL extraction
    if 'notion.so' in value or 'notion.site' in value:
        return extract_id_from_url(value)

    raise ValueError(
        f"Invalid Notion ID: '{id_or_url}'. "
        "Expected UUID or Notion URL."
    )


def extract_id_from_url(url: str) -> str:
    """
    Extract Notion ID from a URL.

    Notion URLs embed the ID as 32 hex characters, either:
    - At end of path: /Page-Title-abc123...
    - As path segment: /abc123...
    - With hyphens: /abc12345-6789-...

    Args:
        url: Notion URL to extract ID from.

    Returns:
        Unhyphenated lowercase UUID.

    Raises:
        ValueError: If ID cannot be extracted from URL.
    """
    # Find all 32-char hex sequences
    matches = re.findall(r'[a-f0-9]{32}', url, re.IGNORECASE)
    if matches:
        return matches[-1].lower()  # Last match is typically the object ID

    # Try hyphenated format
    matches = re.findall(
        r'[a-f0-9]{8}-[a-f0-9]{4}-[a-f0-9]{4}-[a-f0-9]{4}-[a-f0-9]{12}',
        url,
        re.IGNORECASE
    )
    if matches:
        return matches[-1].replace('-', '').lower()

    raise ValueError(f"Could not extract Notion ID from URL: {url}")
