# Notion CLI Command Reference

Complete reference for all Notion CLI commands with examples.

## Table of Contents

- [Pages](#pages)
- [Databases](#databases)
- [Blocks](#blocks)
- [Users](#users)
- [Search](#search)
- [Comments](#comments)

---

## Pages

Work with Notion pages: create, read, update, and archive.

### pages get

Retrieve a page by ID.

```bash
notion pages get <page_id>
```

**Arguments:**
- `page_id` - The ID of the page to retrieve (UUID format)

**Examples:**

```bash
# Get a page
notion pages get 12345678-1234-1234-1234-123456789abc

# Get with table output
notion pages get abc123 --output table

# Verbose mode for debugging
notion pages get abc123 --verbose
```

**Output:** Page object with properties, timestamps, and metadata.

### pages create

Create a new page.

```bash
notion pages create --json <json_input>
```

**Options:**
- `--json` - JSON input (inline, @file, or - for stdin)

**JSON Structure:**

```json
{
  "parent": {
    "database_id": "abc123"
  },
  "properties": {
    "Name": {
      "title": [{"text": {"content": "Page Title"}}]
    }
  },
  "children": []
}
```

**Parent Types:**
- `{"database_id": "..."}` - Create in a database
- `{"page_id": "..."}` - Create as subpage
- `{"data_source_id": "..."}` - Create in a data source (2025 API)

**Examples:**

```bash
# Create page in database
notion pages create --json '{
  "parent": {"database_id": "abc123"},
  "properties": {
    "Name": {"title": [{"text": {"content": "New Task"}}]},
    "Status": {"select": {"name": "Todo"}},
    "Priority": {"number": 1}
  }
}'

# Create subpage with content
notion pages create --json '{
  "parent": {"page_id": "parent123"},
  "properties": {
    "title": {"title": [{"text": {"content": "Child Page"}}]}
  },
  "children": [
    {
      "object": "block",
      "type": "paragraph",
      "paragraph": {
        "rich_text": [{"text": {"content": "Hello, world!"}}]
      }
    }
  ]
}'

# From file
notion pages create --json @new_page.json

# From stdin
cat template.json | notion pages create --json -
```

### pages update

Update page properties.

```bash
notion pages update <page_id> --json <json_input>
```

**Arguments:**
- `page_id` - The ID of the page to update

**Options:**
- `--json` - JSON with properties to update

**Note:** This updates page properties only. To update page content (blocks), use `blocks update` or `blocks append`.

**Examples:**

```bash
# Update a single property
notion pages update abc123 --json '{
  "properties": {
    "Status": {"select": {"name": "Done"}}
  }
}'

# Update multiple properties
notion pages update abc123 --json '{
  "properties": {
    "Name": {"title": [{"text": {"content": "Updated Title"}}]},
    "Priority": {"number": 1},
    "Tags": {"multi_select": [{"name": "urgent"}, {"name": "review"}]}
  }
}'
```

### pages archive

Archive (soft delete) a page.

```bash
notion pages archive <page_id>
```

**Arguments:**
- `page_id` - The ID of the page to archive

**Examples:**

```bash
# Archive a page
notion pages archive abc123

# Archived pages can be restored in Notion UI
```

---

## Databases

Work with Notion databases: create, read, update, and query.

**Important:** The 2025 API uses data sources. See [API Notes](api-notes.md) for details.

### databases get

Retrieve a database by ID.

```bash
notion databases get <database_id>
```

**Arguments:**
- `database_id` - The ID of the database to retrieve

**Examples:**

```bash
# Get database info
notion databases get abc123

# View as table
notion databases get abc123 --output table
```

**Output:** Database object including `data_sources` list with schema information.

### databases create

Create a new database.

```bash
notion databases create --json <json_input>
```

**Options:**
- `--json` - JSON input with database configuration

**JSON Structure (2025 API):**

```json
{
  "parent": {"page_id": "parent_page_id"},
  "title": "Database Title",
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

**Examples:**

```bash
# Create a task database
notion databases create --json '{
  "parent": {"page_id": "parent123"},
  "title": "My Tasks",
  "initial_data_source": {
    "properties": {
      "Name": {"title": {}},
      "Status": {
        "select": {
          "options": [
            {"name": "Todo", "color": "red"},
            {"name": "In Progress", "color": "yellow"},
            {"name": "Done", "color": "green"}
          ]
        }
      },
      "Due Date": {"date": {}},
      "Priority": {"number": {}}
    }
  }
}'
```

### databases update

Update a database.

```bash
notion databases update <database_id> --json <json_input>
```

**Arguments:**
- `database_id` - The ID of the database to update

**Options:**
- `--json` - JSON with updates (currently supports title only)

**Note:** In the 2025 API, schema changes are done through data source endpoints.

**Examples:**

```bash
# Update database title
notion databases update abc123 --json '{
  "title": "Renamed Database"
}'
```

### databases query

Query database contents.

```bash
notion databases query <database_id> [--json <filter_json>]
```

**Arguments:**
- `database_id` - The ID of the database to query

**Options:**
- `--json` - JSON with filter and sort options
- `--data-source-id` - Override data source ID (advanced)

**JSON Structure:**

```json
{
  "filter": {
    "property": "Status",
    "select": {"equals": "Done"}
  },
  "sorts": [
    {"property": "Created", "direction": "descending"}
  ]
}
```

**Filter Examples:**

```bash
# Query all items (no filter)
notion databases query abc123

# Filter by select property
notion databases query abc123 --json '{
  "filter": {
    "property": "Status",
    "select": {"equals": "Done"}
  }
}'

# Filter by date
notion databases query abc123 --json '{
  "filter": {
    "property": "Due Date",
    "date": {"before": "2025-01-01"}
  }
}'

# Compound filter (AND)
notion databases query abc123 --json '{
  "filter": {
    "and": [
      {"property": "Status", "select": {"equals": "Done"}},
      {"property": "Priority", "number": {"greater_than": 5}}
    ]
  }
}'

# Sort by property
notion databases query abc123 --json '{
  "sorts": [
    {"property": "Priority", "direction": "descending"},
    {"property": "Name", "direction": "ascending"}
  ]
}'

# With explicit data source (advanced)
notion databases query abc123 --data-source-id ds_xyz789
```

---

## Blocks

Work with Notion blocks: get, update, delete, and manage children.

**Note:** Pages are blocks in Notion, so block commands work with page content too.

### blocks get

Retrieve a block by ID.

```bash
notion blocks get <block_id>
```

**Arguments:**
- `block_id` - The ID of the block to retrieve

**Examples:**

```bash
# Get a block
notion blocks get abc123
```

### blocks update

Update block content.

```bash
notion blocks update <block_id> --json <json_input>
```

**Arguments:**
- `block_id` - The ID of the block to update

**Options:**
- `--json` - JSON with block-specific content

**Examples:**

```bash
# Update paragraph text
notion blocks update abc123 --json '{
  "paragraph": {
    "rich_text": [{"type": "text", "text": {"content": "Updated text"}}]
  }
}'

# Update heading
notion blocks update abc123 --json '{
  "heading_2": {
    "rich_text": [{"type": "text", "text": {"content": "New Heading"}}]
  }
}'

# Update toggle text (not children)
notion blocks update abc123 --json '{
  "toggle": {
    "rich_text": [{"type": "text", "text": {"content": "Toggle title"}}]
  }
}'
```

### blocks delete

Delete (archive) a block.

```bash
notion blocks delete <block_id>
```

**Arguments:**
- `block_id` - The ID of the block to delete

**Examples:**

```bash
# Delete a block
notion blocks delete abc123
```

**Note:** Returns the archived block with `archived: true`.

### blocks children

List children of a block or page.

```bash
notion blocks children <block_id> [--recursive]
```

**Arguments:**
- `block_id` - The ID of the parent block or page

**Options:**
- `--recursive` - Recursively fetch nested children

**Examples:**

```bash
# Get page content (pages are blocks)
notion blocks children page_abc123

# Get toggle contents
notion blocks children toggle_block_id

# Get entire page tree recursively
notion blocks children page_abc123 --recursive
```

### blocks append

Append children to a block or page.

```bash
notion blocks append <block_id> --json <json_input>
```

**Arguments:**
- `block_id` - The ID of the parent block or page

**Options:**
- `--json` - JSON array of block objects to append
- `--after` - Block ID to insert after (optional)

**Limits:**
- Maximum 100 children per request (auto-chunked)
- Maximum 2 levels of nesting per request

**Examples:**

```bash
# Add paragraph to page
notion blocks append page_abc123 --json '{
  "children": [
    {
      "object": "block",
      "type": "paragraph",
      "paragraph": {
        "rich_text": [{"text": {"content": "New paragraph"}}]
      }
    }
  ]
}'

# Add multiple blocks
notion blocks append page_abc123 --json '{
  "children": [
    {
      "type": "heading_2",
      "heading_2": {
        "rich_text": [{"text": {"content": "Section Title"}}]
      }
    },
    {
      "type": "paragraph",
      "paragraph": {
        "rich_text": [{"text": {"content": "Section content..."}}]
      }
    },
    {
      "type": "bulleted_list_item",
      "bulleted_list_item": {
        "rich_text": [{"text": {"content": "First item"}}]
      }
    }
  ]
}'

# Insert after specific block
notion blocks append page_abc123 --json @blocks.json --after existing_block_id
```

---

## Users

Work with Notion workspace users.

**Note:** User info capability must be enabled in integration settings.

### users list

List all users in the workspace.

```bash
notion users list
```

**Examples:**

```bash
# List all users
notion users list

# Table format
notion users list --output table
```

### users get

Retrieve a user by ID.

```bash
notion users get <user_id>
```

**Arguments:**
- `user_id` - The UUID of the user to retrieve

**Examples:**

```bash
# Get user details
notion users get 12345678-1234-1234-1234-123456789abc
```

### users me

Get the current bot user (the integration).

```bash
notion users me
```

**Examples:**

```bash
# Get current integration info
notion users me

# Useful for verifying API key works
notion users me --output table
```

---

## Search

Search across the workspace.

### search

Search for pages and data sources.

```bash
notion search [--query <text>] [--filter-type <type>] [--json <options>]
```

**Options:**
- `--query, -q` - Search query text
- `--filter-type` - Filter by type: `page` or `data_source`
- `--json` - Advanced search options

**Examples:**

```bash
# Search by text
notion search --query "meeting notes"

# Search only pages
notion search --query "project" --filter-type page

# Search only data sources (databases in 2025 API)
notion search --filter-type data_source

# List all accessible pages (empty query)
notion search --filter-type page

# Advanced: sort by last edited
notion search --json '{
  "query": "tasks",
  "sort": {
    "direction": "descending",
    "timestamp": "last_edited_time"
  }
}'
```

**Note:** `--filter-type database` is deprecated. Use `data_source` instead.

---

## Comments

Work with Notion comments.

**Important limitations:**
- Comment capability must be enabled in integration settings
- Can only retrieve UNRESOLVED comments
- Cannot start new inline (block-level) discussion threads via API

### comments list

List comments on a page or block.

```bash
notion comments list [--page-id <id>] [--block-id <id>]
```

**Options:**
- `--page-id` - Page ID to list comments for
- `--block-id` - Block ID to list comments for

**Examples:**

```bash
# List comments on a page
notion comments list --page-id abc123

# List comments on a specific block
notion comments list --block-id block123
```

**Note:** Only returns unresolved comments. Resolved comments are not accessible via API.

### comments create

Create a new comment.

```bash
notion comments create [--page-id <id>] [--discussion-id <id>] [--text <text>] [--json <rich_text>]
```

**Options:**
- `--page-id` - Page ID to comment on (starts new discussion)
- `--discussion-id` - Discussion ID to reply to (adds to thread)
- `--text` - Plain text comment content
- `--json` - Rich text JSON for advanced formatting

**Examples:**

```bash
# Create page-level comment
notion comments create --page-id abc123 --text "This is a comment"

# Reply to existing discussion
notion comments create --discussion-id disc_xyz --text "This is a reply"

# Rich text comment
notion comments create --page-id abc123 --json '{
  "rich_text": [
    {"type": "text", "text": {"content": "Important: ", "link": null}, "annotations": {"bold": true}},
    {"type": "text", "text": {"content": "Review this section"}}
  ]
}'
```

**Note:** Cannot start new inline discussions on blocks via the API. The `--block-id` option only works if there's already a discussion on that block.

---

## Common Patterns

### Piping and chaining

```bash
# Get page, extract ID, fetch children
PAGE_ID=$(notion search --query "Tasks" --filter-type page | jq -r '.results[0].id')
notion blocks children $PAGE_ID

# Create page from template file
notion pages create --json @templates/task.json

# Query database and process results
notion databases query abc123 | jq '.properties.Name.title[0].text.content'
```

### Error handling in scripts

```bash
#!/bin/bash
set -e

if ! notion users me > /dev/null 2>&1; then
    echo "Error: Cannot connect to Notion API" >&2
    exit 1
fi

# Proceed with operations...
```

### Batch operations

```bash
# Archive all pages in a database matching filter
notion databases query abc123 --json '{"filter": {"property": "Status", "select": {"equals": "Archived"}}}' \
  | jq -r '.id' \
  | while read id; do
      notion pages archive "$id"
    done
```
