# Progress Log

## TICKET-011: Output Formatters

**Date:** 2026-01-10
**Status:** Completed

### Summary

Implemented the output formatters module at `notion_cli/notion_api/formatters.py` to provide multiple output formats for the CLI.

### Implemented Components

1. **OutputFormatter Protocol** - A runtime-checkable Protocol defining the `format(data)` interface that all formatters must implement.

2. **BaseFormatter (ABC)** - Abstract base class providing common functionality:
   - `_is_list()` - Detect if data is a list
   - `_get_type_name()` - Get the type name of a Notion object
   - `_extract_title()` - Extract title from page properties

3. **JSONFormatter** - Pretty-prints JSON with indent=2 for readable output. Outputs the raw API response for maximum fidelity.

4. **TableFormatter** - Creates aligned ASCII tables for terminal display:
   - Configurable `max_width` for truncation
   - Type-specific column layouts:
     - Pages: ID, Title, Type, Created, Last Edited
     - Databases: ID, Title, Data Sources
     - Blocks: ID, Type, Has Children
     - Users: ID, Name, Type
     - Comments: ID, Discussion ID, Created
   - Timestamp formatting (ISO -> YYYY-MM-DD HH:MM)

5. **MarkdownFormatter** - Creates export-friendly markdown with:
   - Hierarchical headers (# for sections, ## for items)
   - Bullet points for properties
   - Code formatting for IDs
   - Blockquotes for comment content

6. **Formatter Registry & Factory**:
   - `_FORMATTER_REGISTRY` - Dictionary mapping names to formatter classes
   - `register_formatter(name, class)` - Register custom formatters
   - `get_formatter(name)` - Factory function to instantiate formatters
   - `list_formatters()` - List available formatter names

### Tests Created

Created 34 tests in `tests/test_formatters.py`:

- **TestJSONFormatter** (7 tests) - Valid JSON output, indent verification
- **TestTableFormatter** (10 tests) - Column alignment, truncation, empty list handling
- **TestMarkdownFormatter** (7 tests) - Valid markdown structure, headers
- **TestFormatterFactory** (6 tests) - Factory function, case insensitivity, error handling
- **TestFormatterRegistry** (2 tests) - Custom formatter registration
- **TestOutputFormatterProtocol** (3 tests) - Protocol implementation verification

### Key Learnings

1. **Protocol vs ABC**: Used both `Protocol` (for type checking) and `ABC` (for shared implementation). The `Protocol` enables duck typing while `ABC` provides common helper methods.

2. **Rich Text Extraction**: The Notion API returns rich text with a `plain_text` field. The `extract_plain_text()` helper from `types.py` handles concatenation of multiple rich text items.

3. **Type-Specific Formatting**: Each Notion type has different fields of interest. Rather than a generic approach, type-specific formatting (e.g., `_format_pages()`, `_format_databases()`) produces more useful output.

4. **Testing Fixtures**: Added `plain_text` fields to test fixtures in `conftest.py` to match actual Notion API responses. This ensures rich text extraction works correctly in tests.

5. **Factory Pattern**: The formatter registry with factory function provides extensibility for future formats (CSV, YAML, etc.) without modifying existing code.

### Files Changed

- **Created:** `notion_cli/notion_api/formatters.py`
- **Created:** `tests/test_formatters.py`
- **Modified:** `notion_cli/notion_api/__init__.py` (added exports)
- **Modified:** `tests/conftest.py` (added `plain_text` to rich text fixtures)

### Integration Points

The formatters integrate with the CLI via:
- `--output` / `-o` flag accepts: `json`, `table`, `markdown`
- `get_formatter(format_name)` returns the appropriate formatter
- `formatter.format(data)` produces formatted output string

### Future Enhancements

- CSV formatter for spreadsheet export
- YAML formatter for configuration files
- HTML formatter for web output
- Rich terminal output (colors, styling) using the `rich` library

---

## TICKET-012: Convenience Commands (Tier 1)

**Date:** 2026-01-11
**Status:** Completed

### Summary

Implemented foundational utilities and Tier 1 convenience commands as specified in the "Notion CLI - Convenience Commands Plan - REVISED.md". This brings user-friendly commands for common operations like searching, listing databases, and reading page content.

### Implemented Components

#### Foundation Modules

1. **utils.py** - ID normalization utilities:
   - `normalize_id(id_or_url)` - Accepts bare UUID, hyphenated UUID, or Notion URLs
   - `extract_id_from_url(url)` - Extracts ID from notion.so/notion.site URLs
   - Handles all common Notion URL formats including private page URLs

2. **pagination.py** - Enhanced pagination helpers:
   - `paginate_with_limit(fetch_page, extract_results, limit)` - Generic pagination with limit support
   - `paginate_blocks(client, block_id, recursive, max_depth)` - Recursive block traversal yielding `(block, depth)` tuples

3. **output.py** - Unified output formatting:
   - `OutputHandler` class supporting `json`, `jsonl`, and `table` formats
   - Streaming JSONL output for pipeable results
   - Configurable table headers and column widths

4. **renderer.py** - Block-to-text rendering:
   - `BlockRenderer` class with stateful list numbering
   - Supports 25+ block types (paragraphs, headings, lists, code, quotes, callouts, tables, etc.)
   - Proper indentation for nested content
   - Handles numbered list counter reset/continuation correctly across depth changes

5. **errors.py** (updated) - Added `@cli_error_handler` decorator:
   - Catches `NotionError`, `CLIError`, and `ValueError`
   - Prints user-friendly messages to stderr
   - Returns appropriate exit codes

#### New Commands

1. **`notion search [query]`** - Search pages and databases
   - Positional `query` argument (optional - omit to list all)
   - `--type page|database` - Filter by object type
   - `--limit N` - Maximum results (default: 100)
   - `--all` - Return all results with no limit
   - Displays: Type, Title, ID, Last Edited

2. **`notion databases list`** - List accessible databases
   - `--limit N` - Maximum results (default: 100)
   - `--all` - Return all results
   - Displays: Title, ID, Last Edited, URL

3. **`notion pages get <page_id>`** - Get page metadata and properties
   - Accepts UUID, hyphenated UUID, or Notion URL
   - Table output shows property names, types, and values
   - JSON output returns full API response

4. **`notion pages read <page_id>`** - Display page content as text
   - `--with-properties` - Include page properties at the top
   - `--max-depth N` - Maximum nesting depth (default: 10)
   - Renders blocks as human-readable markdown-like text

#### CLI Updates

- Added `jsonl` to global `--output` choices
- Added helper functions: `get_client()`, `extract_title_from_item()`, `format_property_value()`
- `format_property_value()` handles all 20+ Notion property types

### Tests Created

Created 60 new tests across 3 test files:

- **test_utils.py** (19 tests):
  - `TestNormalizeId` - Bare/hyphenated UUID, URLs, error cases
  - `TestExtractIdFromUrl` - Various URL formats, edge cases

- **test_pagination.py** (11 tests):
  - `TestPaginateWithLimit` - Single/multi page, limits, empty results
  - `TestPaginateBlocks` - Flat/recursive, max depth, non-recursive mode

- **test_renderer.py** (30 tests):
  - `TestBlockRenderer` - All block types, indentation, list numbering
  - `TestBlockRendererStatefulBehavior` - Counter state, independence

Also updated 5 existing tests in `test_cli.py` to match new CLI interface.

### Key Implementation Details

1. **ID Normalization**: Uses regex patterns to detect UUID formats and extract IDs from various Notion URL patterns. Returns lowercase unhyphenated format (Notion's canonical form).

2. **Numbered List State**: The renderer tracks list counters per depth level. Counters reset when:
   - Exiting numbered lists entirely (any non-numbered-list block)
   - Starting a fresh numbered list after other content
   - Going to a deeper nesting level (new counter for that depth)
   - Counters are preserved when returning to a shallower depth within the same list

3. **Property Formatting**: The `format_property_value()` function handles all Notion property types:
   - Text types: title, rich_text, url, email, phone_number
   - Choice types: select, multi_select, status
   - Date/time: date, created_time, last_edited_time
   - References: relation, people, created_by, last_edited_by
   - Computed: formula, rollup, unique_id
   - Media: files
   - Boolean: checkbox

4. **2025 API Compatibility**: Commands use `data_source` filter type internally while accepting `database` from users for backwards compatibility.

### Files Changed

**Created:**
- `notion_cli/notion_api/utils.py`
- `notion_cli/notion_api/pagination.py`
- `notion_cli/notion_api/output.py`
- `notion_cli/notion_api/renderer.py`
- `tests/test_utils.py`
- `tests/test_pagination.py`
- `tests/test_renderer.py`

**Modified:**
- `notion_cli/notion_api/errors.py` - Added `cli_error_handler` decorator
- `notion_cli/cli.py` - Added imports, helpers, command handlers, parser updates
- `tests/test_cli.py` - Updated tests for new CLI interface

### Test Results

All 285 tests pass (8 skipped for integration tests requiring API key).

### Usage Examples

```bash
# Search for pages containing "meeting"
notion search "meeting" --type page -o table

# List all databases
notion databases list --all

# Get page properties (accepts URL)
notion pages get "https://notion.so/My-Page-abc123..."

# Read page content with properties
notion pages read abc123def456... --with-properties
```

### Future Enhancements (Tier 2+)

- `notion databases query` - Query with filters/sorts
- `notion pages create` - Create pages with content
- `notion blocks append` - Add content to pages
- `notion export` - Export pages/databases to files

---

## TICKET-013: Project Workflow Commands

**Date:** 2026-01-13
**Status:** Completed

### Summary

Implemented the `notion projects` command group to support the Planning Agent workflow, enabling creation of standardized task databases, bulk import of tickets, status updates, and progress tracking.

### Implemented Components

#### Resource Module (`projects.py`)

The resource module was pre-existing and provides:

1. **Schema Definition** - `get_project_schema()` returns the standardized database schema with:
   - Title (title) - Primary field
   - Ticket ID (rich_text) - Auto-generated PROJ-001, PROJ-002, etc.
   - Description (rich_text) - What is being built
   - Acceptance Criteria (rich_text) - How success is verified
   - Validation Approach (rich_text) - Tests, checks, assertions
   - Dependencies (rich_text) - Ticket IDs or "None"
   - Size (select) - XS, S, M, L, XL
   - Agent Profile (select) - Backend, Frontend, DevOps, Reviewer, Full-Stack, Architect, QA
   - Status (status) - Todo, In Progress, In Review, Done, Blocked
   - Review Notes (rich_text) - Reviewer feedback

2. **Core Functions:**
   - `create_project_database(client, parent_id, title)` - Create database with schema
   - `add_ticket(client, database_id, ticket, ticket_id=None)` - Add single ticket with auto-ID
   - `import_tickets(client, database_id, tickets)` - Bulk import with sequential IDs
   - `update_ticket_status(client, page_id, status, review_notes=None)` - Quick status update
   - `get_project_progress(client, database_id)` - Aggregate progress stats
   - `list_tickets(client, database_id, status_filter=None, size_filter=None)` - Filtered listing

3. **Data Classes:**
   - `TicketData` - Input structure for creating tickets
   - `ProjectProgress` - Progress summary with counts and ticket lists

4. **Constants:**
   - `AGENT_PROFILES` - Valid agent profile values
   - `SIZES` - Valid T-shirt sizes
   - `STATUSES` - Valid status values

#### CLI Commands

Added 6 new subcommands under `notion projects`:

| Command | Description |
|---------|-------------|
| `notion projects create "Name" --parent-page <id>` | Create project database with standard schema |
| `notion projects add-ticket <db-id> "Title" [options]` | Add single ticket with auto-generated ID |
| `notion projects import-tickets <db-id> --file <path>` | Bulk import tickets from JSON file |
| `notion projects update-status <page-id> --status <status>` | Update ticket status |
| `notion projects progress <db-id>` | View progress summary by status |
| `notion projects list <db-id> [--status X] [--size Y]` | List tickets with optional filters |

#### Command Options

**`add-ticket` options:**
- `--description TEXT` - What is being built
- `--criteria TEXT` - Acceptance criteria
- `--validation TEXT` - Validation approach
- `--size {XS,S,M,L,XL}` - T-shirt size (default: M)
- `--agent {Backend,Frontend,...}` - Agent profile (default: Full-Stack)
- `--dependencies IDs` - Comma-separated ticket IDs

**`import-tickets` options:**
- `--file PATH` - JSON file path, @file.json syntax, or `-` for stdin

**`update-status` options:**
- `--status {Todo,In Progress,In Review,Done,Blocked}` - New status (required)
- `--review-notes TEXT` - Optional review notes

**`list` options:**
- `--status STATUS` - Filter by status
- `--size SIZE` - Filter by size

### Output Formats

All commands support `--output json|table`:

- **JSON output** - Structured data for scripting
- **Table output** - Human-readable format for terminal use

Example `progress` table output:
```
Project: Auth System Implementation

Status Summary:
  Todo         │ 5
  In Progress  │ 2
  In Review    │ 1
  Done         │ 3
  Blocked      │ 0
  ────────────────
  Total        │ 11

In Progress:
  PROJ-004   │ Implement login endpoint              │ Backend    │ M
  PROJ-007   │ Add rate limiting                     │ Backend    │ S
```

### Tests Created

Created 63 new tests across 2 test files:

**tests/test_resources/test_projects.py** (29 tests):
- `TestProjectSchema` (5 tests) - Schema structure and options
- `TestTicketIdExtraction` (3 tests) - ID parsing
- `TestCreateProjectDatabase` (1 test) - Database creation
- `TestAddTicket` (3 tests) - Single ticket addition
- `TestImportTickets` (3 tests) - Bulk import
- `TestUpdateTicketStatus` (3 tests) - Status updates
- `TestGetProjectProgress` (2 tests) - Progress aggregation
- `TestListTickets` (4 tests) - Filtering
- `TestTicketDataClass` (2 tests) - Data class behavior
- `TestConstants` (3 tests) - Module constants

**tests/test_cli_projects.py** (34 tests):
- `TestProjectsHelpOutput` (8 tests) - Help text verification
- `TestProjectsArgumentParsing` (14 tests) - Argument parsing and validation
- `TestProjectsWithoutSubcommand` (1 test) - Default behavior
- `TestProjectsHandlersMocked` (5 tests) - Handler execution with mocked API
- `TestProjectsImportWithFile` (4 tests) - File/stdin import handling
- `TestProjectsOutputFormats` (2 tests) - JSON output formatting

### Files Changed

**Modified:**
- `notion_cli/notion_api/resources/__init__.py` - Added projects exports
- `notion_cli/cli.py` - Added imports, parser, and 6 handler functions

**Created:**
- `tests/test_resources/test_projects.py`
- `tests/test_cli_projects.py`

### Test Results

All 348 tests pass (previously 285, added 63 new tests).

### Usage Examples

```bash
# Create a project database
notion projects create "Auth System" --parent-page abc123

# Add a ticket
notion projects add-ticket db-123 "Implement login" \
  --description "Add JWT-based authentication" \
  --size M --agent Backend

# Import tickets from Planning Agent output
cat tickets.json | notion projects import-tickets db-123 --file -

# Check progress
notion projects progress db-123

# Update status with review notes
notion projects update-status page-456 --status Done --review-notes "LGTM"

# List in-progress tickets
notion projects list db-123 --status "In Progress" -o table
```

### JSON Import Format

The import command accepts JSON arrays matching Planning Agent output:

```json
[
  {
    "title": "Implement auth middleware",
    "description": "Add JWT validation...",
    "acceptance_criteria": "All protected routes...",
    "validation_approach": "Unit tests...",
    "dependencies": ["PROJ-001"],
    "size": "M",
    "agent_profile": "Backend"
  }
]
```

Notes:
- `ticket_id` is auto-generated (not in JSON)
- All fields except `title` are optional
- `dependencies` can reference IDs created in the same import

### Key Implementation Details

1. **Auto-Generated Ticket IDs**: When adding tickets, the system queries existing tickets to find the highest PROJ-XXX number and generates the next sequential ID.

2. **Argument Validation**: The CLI validates `--size`, `--agent`, and `--status` values against the allowed options using argparse `choices`.

3. **Flexible File Input**: Import supports:
   - Direct file path: `--file tickets.json`
   - @-prefixed path: `--file @tickets.json`
   - Stdin: `--file -`

4. **Progress Aggregation**: The progress command queries all tickets and aggregates counts by status, plus lists tickets currently in "In Progress" or "In Review" states.

5. **Filter Composition**: When both `--status` and `--size` filters are provided, they're combined with an `AND` filter in the Notion API query.
