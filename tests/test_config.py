"""
Tests for configuration module.
"""

import json
import os
import stat
import pytest
from pathlib import Path
from unittest.mock import patch

from notion_cli.notion_api.config import (
    get_api_key,
    get_config,
    save_config,
    mask_api_key,
    API_VERSION,
    DEFAULT_RATE_LIMIT_RPS,
)
from notion_cli.notion_api.errors import AuthenticationError


class TestGetApiKey:
    """Tests for get_api_key function."""

    def test_get_api_key_from_cli_arg(self, clean_env):
        """CLI argument takes highest priority."""
        result = get_api_key(cli_arg="cli_key_12345")
        assert result == "cli_key_12345"

    def test_get_api_key_from_env(self, mock_env_api_key):
        """Environment variable is used when no CLI arg."""
        result = get_api_key()
        assert result == mock_env_api_key

    def test_get_api_key_from_config_file(self, clean_env, temp_config_dir):
        """Config file is used when no CLI arg or env var."""
        config_file = temp_config_dir / "config.json"
        config_file.write_text(json.dumps({"api_key": "file_key_67890"}))

        # Need to patch the module's CONFIG_FILE reference
        with patch("notion_cli.notion_api.config.CONFIG_FILE", config_file):
            result = get_api_key()
            assert result == "file_key_67890"

    def test_api_key_priority_cli_over_env(self, mock_env_api_key):
        """CLI arg takes priority over environment variable."""
        result = get_api_key(cli_arg="cli_key")
        assert result == "cli_key"
        assert result != mock_env_api_key

    def test_api_key_priority_env_over_file(self, mock_env_api_key, temp_config_dir):
        """Environment variable takes priority over config file."""
        config_file = temp_config_dir / "config.json"
        config_file.write_text(json.dumps({"api_key": "file_key"}))

        with patch("notion_cli.notion_api.config.CONFIG_FILE", config_file):
            result = get_api_key()
            assert result == mock_env_api_key

    def test_missing_api_key_raises(self, clean_env, temp_config_dir):
        """AuthenticationError raised when no API key found."""
        # Ensure config file doesn't exist
        config_file = temp_config_dir / "config.json"
        if config_file.exists():
            config_file.unlink()

        with patch("notion_cli.notion_api.config.CONFIG_FILE", config_file):
            with pytest.raises(AuthenticationError) as exc_info:
                get_api_key()

            assert "No Notion API key found" in str(exc_info.value)


class TestGetConfig:
    """Tests for get_config function."""

    def test_get_config_basic(self, mock_env_api_key):
        """Basic config loading from environment."""
        config = get_config()

        assert config.api_key == mock_env_api_key
        assert config.api_version == API_VERSION
        assert config.rate_limit_rps == DEFAULT_RATE_LIMIT_RPS
        assert config.output_format == "json"

    def test_get_config_cli_overrides(self, mock_env_api_key):
        """CLI arguments override defaults."""
        config = get_config(
            cli_output_format="table",
            cli_verbose=True,
            cli_quiet=False,
        )

        assert config.output_format == "table"
        assert config.verbose is True

    def test_get_config_env_rate_limit(self, mock_env_api_key, monkeypatch):
        """Rate limit can be overridden via environment."""
        monkeypatch.setenv("NOTION_RATE_LIMIT_RPS", "5.0")

        config = get_config()

        assert config.rate_limit_rps == 5.0

    def test_get_config_env_api_version(self, mock_env_api_key, monkeypatch):
        """API version can be overridden via environment."""
        monkeypatch.setenv("NOTION_API_VERSION", "2024-01-01")

        config = get_config()

        assert config.api_version == "2024-01-01"


class TestSaveConfig:
    """Tests for save_config function."""

    def test_save_config_creates_file(self, temp_config_dir):
        """Config file is created with correct content."""
        with patch("notion_cli.notion_api.config.CONFIG_DIR", temp_config_dir):
            with patch(
                "notion_cli.notion_api.config.CONFIG_FILE",
                temp_config_dir / "config.json"
            ):
                path = save_config("test_key_12345")

                assert path.exists()
                content = json.loads(path.read_text())
                assert content["api_key"] == "test_key_12345"

    def test_save_config_sets_permissions(self, temp_config_dir):
        """Config file has restrictive permissions (0600)."""
        config_file = temp_config_dir / "config.json"

        with patch("notion_cli.notion_api.config.CONFIG_DIR", temp_config_dir):
            with patch("notion_cli.notion_api.config.CONFIG_FILE", config_file):
                save_config("test_key")

                mode = config_file.stat().st_mode
                # Check only owner has read/write
                assert mode & stat.S_IRUSR  # Owner can read
                assert mode & stat.S_IWUSR  # Owner can write
                assert not (mode & stat.S_IRWXG)  # Group has no permissions
                assert not (mode & stat.S_IRWXO)  # Others have no permissions


class TestConfigFilePermissions:
    """Tests for config file permission warnings."""

    def test_warns_on_world_readable(self, temp_config_dir, monkeypatch):
        """Warning issued if config file is world-readable."""
        config_file = temp_config_dir / "config.json"
        config_file.write_text(json.dumps({"api_key": "test_key"}))
        config_file.chmod(stat.S_IRUSR | stat.S_IRGRP | stat.S_IROTH)  # 0644

        with patch("notion_cli.notion_api.config.CONFIG_FILE", config_file):
            with pytest.warns(UserWarning, match="overly permissive"):
                get_api_key()


class TestMaskApiKey:
    """Tests for API key masking."""

    def test_mask_api_key_long(self):
        """Long API keys show first/last 4 chars."""
        key = "secret_abcdefghijklmnop_12345"
        masked = mask_api_key(key)

        assert masked == "secr...2345"
        assert "abcdefghijklmnop" not in masked

    def test_mask_api_key_short(self):
        """Short API keys are fully masked."""
        key = "short_key"
        masked = mask_api_key(key)

        assert masked == "****"


class TestAPIVersion:
    """Tests for API version constant."""

    def test_api_version_is_2025(self):
        """API version is set to 2025-09-03 (post-data-source model)."""
        assert API_VERSION == "2025-09-03"
