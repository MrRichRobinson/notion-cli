# Notion CLI

A full-featured command-line interface for the Notion API, built for the **2025 API model** (version `2025-09-03`).

## Features

- Complete support for all Notion resources: Pages, Databases, Blocks, Users, Search, Comments
- 2025 API model support with data sources for database queries
- Adaptive rate limiting using monotonic time (no penalty for slow requests)
- Automatic retry with exponential backoff for transient errors
- Multiple output formats: JSON, table, markdown
- Flexible JSON input: inline, from file, or from stdin

## Installation

### From PyPI (recommended)

```bash
pip install notion-cli
```

### From source

```bash
git clone https://github.com/yourusername/notion-cli.git
cd notion-cli
pip install -e .
```

### Development installation

```bash
pip install -e ".[dev]"
```

## Configuration

### API Key Setup

The CLI requires a Notion API key (integration token). Get one from [Notion's My Integrations page](https://www.notion.so/my-integrations).

**Option 1: Environment variable (recommended for scripts/CI)**

```bash
export NOTION_API_KEY="secret_abc123..."
```

**Option 2: Config file (convenient for interactive use)**

```bash
# Create config directory
mkdir -p ~/.notion

# Save your API key (file will be created with restricted permissions)
echo '{"api_key": "secret_abc123..."}' > ~/.notion/config.json
chmod 600 ~/.notion/config.json
```

**Option 3: Command line flag**

```bash
notion --api-key "secret_abc123..." pages get <page_id>
```

Priority order: CLI flag > environment variable > config file.

### Configuration Options

The config file (`~/.notion/config.json`) supports these options:

```json
{
  "api_key": "secret_abc123...",
  "api_version": "2025-09-03",
  "rate_limit_rps": 3.0,
  "output_format": "json",
  "verbose": false,
  "quiet": false,
  "default_database_id": "optional-default-db-id"
}
```

Environment variable overrides:
- `NOTION_API_KEY` - API key
- `NOTION_API_VERSION` - API version
- `NOTION_RATE_LIMIT_RPS` - Rate limit (requests per second)

## Quick Start

### View current integration info

```bash
notion users me
```

### Get a page

```bash
notion pages get 12345678-1234-1234-1234-123456789abc
```

### Search your workspace

```bash
notion search --query "meeting notes" --filter-type page
```

### Query a database

```bash
notion databases query abc123 --json '{"filter": {"property": "Status", "select": {"equals": "Done"}}}'
```

### Create a page

```bash
notion pages create --json '{
  "parent": {"database_id": "abc123"},
  "properties": {
    "Name": {"title": [{"text": {"content": "New Task"}}]},
    "Status": {"select": {"name": "Todo"}}
  }
}'
```

### Pipe JSON from a file

```bash
notion pages create --json @page_template.json
```

### Pipe JSON from stdin

```bash
cat payload.json | notion pages update abc123 --json -
```

## Command Overview

| Command | Description |
|---------|-------------|
| `notion pages` | Create, get, update, archive pages |
| `notion databases` | Create, get, update, query databases |
| `notion blocks` | Get, update, delete blocks; manage children |
| `notion users` | List users, get user info, get current bot |
| `notion search` | Search across the workspace |
| `notion comments` | List and create comments |

Use `notion <command> --help` for detailed usage.

## Understanding the 2025 API Model

The Notion API changed significantly in 2025. The key concept to understand is **data sources**.

### Before 2025

```
Database (contains schema + data)
  └── Query directly: POST /databases/{id}/query
```

### After 2025 (version 2025-09-03)

```
Database (container)
  └── Data Sources (contain schema + data)
        └── Query via: POST /data_sources/{data_source_id}/query
```

### What this means for you

**The CLI handles this automatically.** When you run:

```bash
notion databases query <database_id>
```

The CLI internally:
1. Fetches the database to discover its data sources
2. Uses the first data source ID
3. Queries via the data source endpoint

**For advanced users**, you can specify a data source directly:

```bash
notion databases query <database_id> --data-source-id <data_source_id>
```

### Search filter changes

In the 2025 API, search filter values changed:

| Before | After |
|--------|-------|
| `--filter-type database` | `--filter-type data_source` |
| `--filter-type page` | `--filter-type page` (unchanged) |

The CLI accepts `database` for backwards compatibility but will issue a deprecation warning.

## Global Options

| Option | Description |
|--------|-------------|
| `--api-key KEY` | Notion API key |
| `-o, --output FORMAT` | Output format: `json` (default), `table`, `markdown` |
| `-v, --verbose` | Enable debug output |
| `-q, --quiet` | Suppress non-essential output |
| `--version` | Show version and exit |

## JSON Input

All commands that accept JSON data support three input methods:

```bash
# Inline JSON
notion pages create --json '{"parent": {...}}'

# From file (prefix with @)
notion pages create --json @payload.json

# From stdin (use -)
cat payload.json | notion pages create --json -
```

## Exit Codes

| Code | Meaning |
|------|---------|
| 0 | Success |
| 1 | Notion API error (404, validation, permission) |
| 2 | CLI misuse (bad arguments, JSON parse error) |
| 3 | Transient error (rate limit after retries, timeout) |

## Rate Limiting

The CLI respects Notion's rate limits (~3 requests/second) using adaptive throttling:

- Tracks the next allowed request time using monotonic clock
- Doesn't penalize slow requests (only enforces minimum interval)
- Respects `Retry-After` headers on 429 responses
- Configurable via `NOTION_RATE_LIMIT_RPS` environment variable

## Examples

See the [examples/](examples/) directory for sample scripts:

- `backup_database.sh` - Export a database to JSON
- `create_from_template.sh` - Create pages from a template

## Documentation

- [Command Reference](docs/commands.md) - Detailed command documentation
- [API Notes](docs/api-notes.md) - 2025 API changes and limitations

## Troubleshooting

### 403 Forbidden

**Cause:** Integration lacks required permissions.

**Solutions:**
1. Ensure the page/database is shared with your integration
2. For comments: Enable "Read comments" and "Insert comments" capabilities
3. For users: Enable "User information" capability

### 404 Not Found

**Cause:** Resource doesn't exist or isn't accessible.

**Solutions:**
1. Verify the ID is correct (check for typos)
2. Ensure the resource is shared with your integration
3. Resource may have been deleted

### 429 Too Many Requests

**Cause:** Rate limit exceeded.

**Solutions:**
1. Wait for the retry period (CLI handles this automatically)
2. Reduce request frequency in scripts
3. Lower `NOTION_RATE_LIMIT_RPS` for more conservative rate limiting

### Invalid API Key

**Cause:** API key is missing, malformed, or revoked.

**Solutions:**
1. Check that `NOTION_API_KEY` is set correctly
2. Regenerate the key from Notion's integration settings
3. Ensure the key starts with `secret_`

## License

MIT License - see LICENSE file for details.

## Contributing

Contributions are welcome! Please see CONTRIBUTING.md for guidelines.
