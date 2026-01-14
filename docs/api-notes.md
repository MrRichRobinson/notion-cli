# Notion API Notes

Technical documentation on the 2025 Notion API model, limitations, and behaviors.

## Table of Contents

- [2025 API Model Changes](#2025-api-model-changes)
- [API Limitations](#api-limitations)
- [Rate Limiting](#rate-limiting)
- [Error Codes](#error-codes)
- [Authentication](#authentication)

---

## 2025 API Model Changes

The Notion API version `2025-09-03` introduced significant changes to how databases work. This section explains the changes and how the CLI handles them.

### Data Sources Model

**Before 2025:**
- Databases contained schema (`properties`) and data directly
- Query endpoint: `POST /databases/{database_id}/query`
- Search filter values: `page` or `database`

**After 2025 (version 2025-09-03):**
- Databases are containers that hold **data sources**
- Each data source has its own schema in `properties`
- Query endpoint: `POST /data_sources/{data_source_id}/query`
- Search filter values: `page` or `data_source`

### Database Structure Comparison

**Pre-2025 Database Response:**
```json
{
  "object": "database",
  "id": "abc123",
  "title": [...],
  "properties": {
    "Name": {"type": "title", ...},
    "Status": {"type": "select", ...}
  }
}
```

**2025 Database Response:**
```json
{
  "object": "database",
  "id": "abc123",
  "title": [...],
  "data_sources": [
    {
      "id": "ds_xyz789",
      "type": "default",
      "properties": {
        "Name": {"type": "title", ...},
        "Status": {"type": "select", ...}
      }
    }
  ]
}
```

### How the CLI Handles This

The CLI abstracts away this complexity. When you run:

```bash
notion databases query <database_id>
```

The CLI internally:

1. **GET** `/databases/{database_id}` to retrieve the database
2. Extracts the first data source ID from `data_sources[0].id`
3. **POST** `/data_sources/{data_source_id}/query` with your filter/sort

For advanced use cases, you can bypass auto-discovery:

```bash
notion databases query <database_id> --data-source-id <specific_data_source_id>
```

### Creating Databases (2025 Model)

When creating a database, the schema is specified in `initial_data_source`:

```json
{
  "parent": {"page_id": "parent123"},
  "title": [{"text": {"content": "Tasks"}}],
  "initial_data_source": {
    "properties": {
      "Name": {"title": {}},
      "Status": {
        "select": {
          "options": [
            {"name": "Todo", "color": "red"},
            {"name": "Done", "color": "green"}
          ]
        }
      }
    }
  }
}
```

### Search Filter Changes

| Pre-2025 | 2025 API | Notes |
|----------|----------|-------|
| `"database"` | `"data_source"` | Databases are now containers |
| `"page"` | `"page"` | Unchanged |

The CLI accepts `--filter-type database` for backwards compatibility but issues a deprecation warning and converts it to `data_source` internally.

---

## API Limitations

### Comments

| Limitation | Description |
|------------|-------------|
| **Unresolved only** | API only returns unresolved comments. Resolved comments are not accessible. |
| **No new inline threads** | Cannot start new inline (block-level) discussion threads via API. Can only reply to existing discussions. |
| **Capability required** | Integration must have "Read comments" and "Insert comments" capabilities enabled. |

**Workaround for inline discussions:** Create comments on the page level, or manually start an inline discussion in the Notion UI first, then reply via API.

### Blocks

| Limitation | Description |
|------------|-------------|
| **100 children per request** | Maximum 100 blocks can be appended in a single request. The CLI auto-chunks larger lists. |
| **2 nesting levels** | Maximum 2 levels of nesting per append request. For deeper nesting, make multiple requests. |
| **Cannot update children via update** | `blocks.update` only updates the block itself, not its children. Use `blocks.append` for children. |
| **PATCH method for append** | Block children append uses PATCH, not POST. |

**Example: Chunked append**

The CLI automatically handles chunking:

```python
# Internal behavior - 150 blocks are split into two requests:
# Request 1: blocks[0:100]
# Request 2: blocks[100:150] (with after=last_block_from_request_1)
```

### Pages

| Limitation | Description |
|------------|-------------|
| **Properties only via update** | `pages.update` modifies properties only. To modify page content, use `blocks.append`. |
| **Soft delete only** | `pages.archive` is a soft delete. Permanent deletion must be done via Notion UI (empty trash). |

### Databases

| Limitation | Description |
|------------|-------------|
| **Data source discovery** | Must GET database to discover data source IDs before querying (CLI handles this automatically). |
| **Schema changes** | In 2025 model, schema updates go through data source endpoints, not database endpoint. |
| **100 results per page** | Query pagination returns max 100 results per API call. |

### Search

| Limitation | Description |
|------------|-------------|
| **Integration access only** | Only returns objects the integration has been granted access to. |
| **No full-text search in page content** | Searches titles and properties, not full block content. |
| **Limited sorting** | Can only sort by `last_edited_time`. |

### Users

| Limitation | Description |
|------------|-------------|
| **Capability required** | Integration must have "User information" capability enabled. |
| **Workspace scope** | Only returns users in workspaces where integration is installed. |

---

## Rate Limiting

### Default Limits

Notion enforces approximately **3 requests per second** per integration.

### How the CLI Handles Rate Limits

The CLI uses **adaptive rate limiting** with monotonic time:

```python
# Tracks next allowed request time
# Does NOT penalize slow requests
# Only enforces minimum interval between request STARTS

next_allowed_time = current_time + (1.0 / requests_per_second)
```

### 429 Response Handling

When the API returns 429 Too Many Requests:

1. CLI reads `Retry-After` header (if present)
2. Updates internal `next_allowed_time` to respect the wait period
3. Retries the request (up to 3 times by default)
4. If still rate limited after retries, raises `RateLimitError`

### Configuring Rate Limits

```bash
# Environment variable
export NOTION_RATE_LIMIT_RPS=2.0  # More conservative

# Config file (~/.notion/config.json)
{
  "rate_limit_rps": 2.5
}
```

### Best Practices

1. **Batch operations wisely** - Avoid tight loops making many requests
2. **Use pagination limits** - Request only needed page sizes
3. **Cache when possible** - Store results to avoid repeated fetches
4. **Handle 429 gracefully** - CLI does this automatically, but scripts should check exit codes

---

## Error Codes

### HTTP Status Codes

| Code | Name | Retry? | Description |
|------|------|--------|-------------|
| 200 | OK | - | Request succeeded |
| 400 | Bad Request | No | Invalid request (malformed JSON, invalid parameters) |
| 401 | Unauthorized | No | Invalid or missing API key |
| 403 | Forbidden | No | Valid key but lacks permission for operation |
| 404 | Not Found | No | Resource doesn't exist or not accessible |
| 409 | Conflict | No | Transaction conflict (rare) |
| 429 | Too Many Requests | Yes | Rate limit exceeded |
| 500 | Internal Server Error | Yes | Notion server error |
| 502 | Bad Gateway | Yes | Upstream server error |
| 503 | Service Unavailable | Yes | Notion temporarily unavailable |
| 504 | Gateway Timeout | Yes | Request timeout |

### CLI Exit Codes

| Code | Meaning | When |
|------|---------|------|
| 0 | Success | Operation completed successfully |
| 1 | Notion Error | API returned 400, 401, 403, 404, or unrecoverable error |
| 2 | CLI Misuse | Invalid arguments, JSON parse error, file not found |
| 3 | Transient Error | Rate limit after retries, timeout after retries |

### Common Error Scenarios

**400 Bad Request - Validation Error**
```
Notion API Error: validation_error: body.filter.property is required
```
Cause: Malformed filter/sort JSON
Solution: Check JSON syntax and required fields

**401 Unauthorized**
```
Notion API Error: unauthorized: Invalid API key
```
Cause: API key missing, invalid, or revoked
Solution: Check `NOTION_API_KEY` environment variable

**403 Forbidden**
```
Notion API Error: restricted_resource: Integration doesn't have access
```
Causes:
- Resource not shared with integration
- Missing capability (comments, user info)

Solutions:
- Share page/database with integration in Notion
- Enable required capabilities in integration settings

**404 Not Found**
```
Notion API Error: object_not_found: Page not found
```
Causes:
- Invalid ID
- Resource deleted
- Not shared with integration

Solutions:
- Verify ID is correct
- Check if resource exists in Notion
- Share with integration

**429 Too Many Requests**
```
Rate limit exceeded after retries
```
Cause: Making requests too quickly
Solution: CLI handles automatically; increase retry delay if persistent

---

## Authentication

### API Key Format

Notion API keys (integration tokens) follow this format:
```
secret_XXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXX
```

Always starts with `secret_` prefix.

### Security Best Practices

1. **Never commit API keys** - Use environment variables or config files
2. **Restrict file permissions** - Config file should be `chmod 600`
3. **Use minimal permissions** - Only enable capabilities your integration needs
4. **Rotate keys periodically** - Regenerate from Notion integration settings

### Required Headers

Every API request includes:

```http
Authorization: Bearer secret_xxx...
Notion-Version: 2025-09-03
Content-Type: application/json
```

The CLI handles these automatically.

### Capability Scopes

When creating a Notion integration, enable only needed capabilities:

| Capability | Required For |
|------------|--------------|
| Read content | Reading pages, databases, blocks |
| Update content | Creating/updating pages, databases, blocks |
| Insert content | Creating new pages, blocks |
| Read comments | Listing comments |
| Insert comments | Creating comments |
| Read user information | Listing users, getting user details |

**Note:** Pages/databases must also be explicitly shared with the integration, even with all capabilities enabled.

---

## API Version

This CLI targets Notion API version `2025-09-03`.

To use a different version (not recommended):

```bash
export NOTION_API_VERSION=2024-01-01

# Or in config file
{
  "api_version": "2024-01-01"
}
```

**Warning:** Older API versions may not support data sources model and will have different behaviors.
