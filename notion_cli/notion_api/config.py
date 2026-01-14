"""
Configuration management for Notion CLI.

Handles API key retrieval and configuration loading with priority:
1. CLI argument (--api-key)
2. Environment variable (NOTION_API_KEY)
3. Config file (~/.notion/config.json)
"""

from __future__ import annotations

import json
import os
import stat
import warnings
from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional

from notion_cli.notion_api.errors import AuthenticationError

# Current stable Notion API version (post-data-source model)
API_VERSION = "2025-09-03"

# Default rate limit (requests per second) - Notion's documented limit is ~3/s
DEFAULT_RATE_LIMIT_RPS = 3.0

# Config file location
CONFIG_DIR = Path.home() / ".notion"
CONFIG_FILE = CONFIG_DIR / "config.json"


@dataclass
class NotionConfig:
    """Configuration container for Notion CLI."""

    api_key: str
    api_version: str = API_VERSION
    rate_limit_rps: float = DEFAULT_RATE_LIMIT_RPS
    verbose: bool = False
    quiet: bool = False
    output_format: str = "json"

    # Additional settings that can be loaded from config file
    default_database_id: Optional[str] = None
    extra: dict = field(default_factory=dict)


def get_api_key(cli_arg: Optional[str] = None) -> str:
    """
    Retrieve API key with priority: CLI arg > environment > config file.

    Args:
        cli_arg: API key passed via command line argument.

    Returns:
        The Notion API key.

    Raises:
        AuthenticationError: If no API key is found in any source.
    """
    # Priority 1: CLI argument
    if cli_arg:
        return cli_arg

    # Priority 2: Environment variable
    env_key = os.environ.get("NOTION_API_KEY")
    if env_key:
        return env_key

    # Priority 3: Config file
    if CONFIG_FILE.exists():
        _check_config_file_permissions(CONFIG_FILE)
        try:
            with open(CONFIG_FILE, "r") as f:
                config_data = json.load(f)
                if api_key := config_data.get("api_key"):
                    return api_key
        except (json.JSONDecodeError, IOError) as e:
            warnings.warn(f"Failed to read config file {CONFIG_FILE}: {e}")

    raise AuthenticationError(
        "No Notion API key found. Please provide one via:\n"
        "  1. --api-key command line argument\n"
        "  2. NOTION_API_KEY environment variable\n"
        "  3. ~/.notion/config.json file with 'api_key' field"
    )


def get_config(
    cli_api_key: Optional[str] = None,
    cli_output_format: Optional[str] = None,
    cli_verbose: bool = False,
    cli_quiet: bool = False,
) -> NotionConfig:
    """
    Build configuration from all sources.

    Args:
        cli_api_key: API key from command line.
        cli_output_format: Output format from command line.
        cli_verbose: Verbose flag from command line.
        cli_quiet: Quiet flag from command line.

    Returns:
        NotionConfig with all settings resolved.
    """
    # Load base config from file if it exists
    file_config: dict = {}
    if CONFIG_FILE.exists():
        _check_config_file_permissions(CONFIG_FILE)
        try:
            with open(CONFIG_FILE, "r") as f:
                file_config = json.load(f)
        except (json.JSONDecodeError, IOError):
            pass

    # Environment overrides
    env_rate_limit = os.environ.get("NOTION_RATE_LIMIT_RPS")
    env_api_version = os.environ.get("NOTION_API_VERSION")

    return NotionConfig(
        api_key=get_api_key(cli_api_key),
        api_version=env_api_version or file_config.get("api_version", API_VERSION),
        rate_limit_rps=float(env_rate_limit) if env_rate_limit else file_config.get(
            "rate_limit_rps", DEFAULT_RATE_LIMIT_RPS
        ),
        verbose=cli_verbose or file_config.get("verbose", False),
        quiet=cli_quiet or file_config.get("quiet", False),
        output_format=cli_output_format or file_config.get("output_format", "json"),
        default_database_id=file_config.get("default_database_id"),
        extra={k: v for k, v in file_config.items() if k not in {
            "api_key", "api_version", "rate_limit_rps", "verbose", "quiet",
            "output_format", "default_database_id"
        }},
    )


def save_config(api_key: str, **kwargs) -> Path:
    """
    Save configuration to the config file.

    Args:
        api_key: The Notion API key to save.
        **kwargs: Additional configuration options.

    Returns:
        Path to the saved config file.
    """
    CONFIG_DIR.mkdir(parents=True, exist_ok=True)

    config_data = {"api_key": api_key, **kwargs}

    with open(CONFIG_FILE, "w") as f:
        json.dump(config_data, f, indent=2)

    # Set restrictive permissions (owner read/write only)
    CONFIG_FILE.chmod(stat.S_IRUSR | stat.S_IWUSR)

    return CONFIG_FILE


def _check_config_file_permissions(path: Path) -> None:
    """
    Warn if config file has overly permissive permissions.

    Args:
        path: Path to the config file.
    """
    try:
        mode = path.stat().st_mode
        # Check if group or others have any permissions
        if mode & (stat.S_IRWXG | stat.S_IRWXO):
            warnings.warn(
                f"Config file {path} has overly permissive permissions. "
                f"Consider running: chmod 600 {path}",
                UserWarning,
            )
    except OSError:
        pass


def mask_api_key(api_key: str) -> str:
    """
    Mask an API key for safe logging/display.

    Args:
        api_key: The full API key.

    Returns:
        Masked version showing only first/last 4 characters.
    """
    if len(api_key) <= 12:
        return "****"
    return f"{api_key[:4]}...{api_key[-4:]}"
