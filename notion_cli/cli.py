"""
CLI for the Notion API.

Provides command-line access to Notion pages, databases, blocks, users,
search, and comments through a unified interface.
"""

from __future__ import annotations

import argparse
import json
import logging
import sys
from typing import Optional

from notion_cli import __version__
from notion_cli.notion_api.client import NotionClient
from notion_cli.notion_api.config import get_api_key
from notion_cli.notion_api.errors import (
    NotionError,
    CLIError,
    JSONParseError,
    EXIT_SUCCESS,
    EXIT_NOTION_ERROR,
    EXIT_CLI_MISUSE,
    EXIT_TRANSIENT_ERROR,
    cli_error_handler,
)
from notion_cli.notion_api.resources.pages import create_page, get_page
from notion_cli.notion_api.resources.databases import query_database
from notion_cli.notion_api.resources.blocks import get_block_children
from notion_cli.notion_api.resources.search import search
from notion_cli.notion_api.resources.projects import (
    create_project_database,
    add_ticket,
    import_tickets,
    update_ticket_status,
    get_project_progress,
    list_tickets,
    TicketData,
    AGENT_PROFILES,
    SIZES,
    STATUSES,
)
from notion_cli.notion_api.formatters import get_formatter
from notion_cli.notion_api.types import extract_plain_text, Block, Page, DataSource
from notion_cli.notion_api.utils import normalize_id
from notion_cli.notion_api.output import OutputHandler
from notion_cli.notion_api.pagination import paginate_with_limit, paginate_blocks
from notion_cli.notion_api.renderer import BlockRenderer

logger = logging.getLogger(__name__)


# =============================================================================
# Helper Functions
# =============================================================================


def get_client(args: argparse.Namespace) -> NotionClient:
    """Get a NotionClient instance from args."""
    api_key = args.api_key if hasattr(args, "api_key") and args.api_key else get_api_key()
    return NotionClient(api_key=api_key)


def extract_title_from_item(item: dict) -> str:
    """
    Extract title from a page or data source response.

    Args:
        item: Raw API response dict.

    Returns:
        Title string or "Untitled".
    """
    # For pages - check properties for title type
    properties = item.get("properties", {})
    for prop_name, prop_value in properties.items():
        if prop_value.get("type") == "title":
            title_array = prop_value.get("title", [])
            return extract_plain_text(title_array) or "Untitled"

    # For data sources - check title array directly
    title_array = item.get("title", [])
    if title_array:
        return extract_plain_text(title_array) or "Untitled"

    return "Untitled"


def format_property_value(prop: dict) -> str:
    """
    Format a property value for display.

    Args:
        prop: Property value dict from API.

    Returns:
        Formatted string representation.
    """
    prop_type = prop.get("type", "")

    if prop_type == "title":
        return extract_plain_text(prop.get("title", []))
    elif prop_type == "rich_text":
        return extract_plain_text(prop.get("rich_text", []))
    elif prop_type == "number":
        val = prop.get("number")
        return str(val) if val is not None else ""
    elif prop_type == "select":
        select = prop.get("select")
        return select.get("name", "") if select else ""
    elif prop_type == "multi_select":
        options = prop.get("multi_select", [])
        return ", ".join(opt.get("name", "") for opt in options)
    elif prop_type == "date":
        date = prop.get("date")
        if date:
            start = date.get("start", "")
            end = date.get("end")
            return f"{start} - {end}" if end else start
        return ""
    elif prop_type == "checkbox":
        return "Yes" if prop.get("checkbox") else "No"
    elif prop_type == "url":
        return prop.get("url", "")
    elif prop_type == "email":
        return prop.get("email", "")
    elif prop_type == "phone_number":
        return prop.get("phone_number", "")
    elif prop_type == "formula":
        formula = prop.get("formula", {})
        formula_type = formula.get("type", "")
        return str(formula.get(formula_type, ""))
    elif prop_type == "relation":
        relations = prop.get("relation", [])
        return ", ".join(r.get("id", "")[:8] + "..." for r in relations)
    elif prop_type == "rollup":
        rollup = prop.get("rollup", {})
        rollup_type = rollup.get("type", "")
        if rollup_type == "array":
            return f"[{len(rollup.get('array', []))} items]"
        return str(rollup.get(rollup_type, ""))
    elif prop_type == "people":
        people = prop.get("people", [])
        return ", ".join(p.get("name", p.get("id", "")[:8]) for p in people)
    elif prop_type == "files":
        files = prop.get("files", [])
        return ", ".join(f.get("name", "file") for f in files)
    elif prop_type == "created_time":
        return prop.get("created_time", "")[:10]
    elif prop_type == "created_by":
        user = prop.get("created_by", {})
        return user.get("name", user.get("id", "")[:8])
    elif prop_type == "last_edited_time":
        return prop.get("last_edited_time", "")[:10]
    elif prop_type == "last_edited_by":
        user = prop.get("last_edited_by", {})
        return user.get("name", user.get("id", "")[:8])
    elif prop_type == "status":
        status = prop.get("status")
        return status.get("name", "") if status else ""
    elif prop_type == "unique_id":
        uid = prop.get("unique_id", {})
        prefix = uid.get("prefix", "")
        number = uid.get("number", "")
        return f"{prefix}-{number}" if prefix else str(number)
    else:
        return f"[{prop_type}]"


# =============================================================================
# JSON Input Helpers
# =============================================================================


def add_json_input_args(parser: argparse.ArgumentParser) -> None:
    """Add standardized JSON input argument to a parser."""
    parser.add_argument(
        "--json",
        metavar="JSON",
        help="JSON input: inline '{...}', @file.json, or - for stdin",
    )


def parse_json_input(json_arg: Optional[str]) -> Optional[dict]:
    """
    Parse JSON input from various sources.

    Args:
        json_arg: JSON string, @filename, or - for stdin.

    Returns:
        Parsed dict or None if json_arg is None.

    Raises:
        JSONParseError: If JSON cannot be parsed.
    """
    if json_arg is None:
        return None

    try:
        if json_arg == "-":
            return json.load(sys.stdin)
        if json_arg.startswith("@"):
            filepath = json_arg[1:]
            try:
                with open(filepath) as f:
                    return json.load(f)
            except FileNotFoundError:
                raise JSONParseError(f"File not found: {filepath}", source=filepath)
            except IOError as e:
                raise JSONParseError(f"Cannot read file: {e}", source=filepath)
        return json.loads(json_arg)
    except json.JSONDecodeError as e:
        source = "stdin" if json_arg == "-" else (json_arg[1:] if json_arg.startswith("@") else "inline")
        raise JSONParseError(f"Invalid JSON: {e}", source=source)


# =============================================================================
# Stub Handlers (Not Implemented)
# =============================================================================


def not_implemented_handler(args: argparse.Namespace) -> int:
    """Placeholder handler for unimplemented commands."""
    print("Not implemented", file=sys.stderr)
    return EXIT_SUCCESS


# =============================================================================
# Implemented Command Handlers
# =============================================================================


def handle_pages_create_in_db(args: argparse.Namespace) -> int:
    """Create a page in a database with automatic title property discovery."""
    try:
        api_key = args.api_key if hasattr(args, "api_key") and args.api_key else get_api_key()
        client = NotionClient(api_key=api_key)

        # Step 1: Discover the title property name by querying database for one row
        title_prop_name = "Name"  # Default fallback
        try:
            # Get just the first result, don't iterate through all pages
            results_iter = query_database(client, args.database_id, page_size=1)
            first_result = next(results_iter, None)
            if first_result:
                # Find the title property from the sample row
                for prop_name, prop_val in first_result.properties.items():
                    if prop_val.get("type") == "title":
                        title_prop_name = prop_name
                        break
        except NotionError as e:
            print(f"Warning: Could not discover title property: {e}", file=sys.stderr)
            print(f"Using default property name: {title_prop_name}", file=sys.stderr)

        # Step 2: Build properties dict
        properties = {
            title_prop_name: {
                "title": [{"type": "text", "text": {"content": args.title}}]
            }
        }

        # Step 3: Merge in any extra properties from --json
        if hasattr(args, "json") and args.json:
            extra_props = parse_json_input(args.json)
            if extra_props:
                properties.update(extra_props)

        # Step 4: Create the page
        page = create_page(client, args.database_id, "database_id", properties)

        print(f"Created: {page.raw.get('url')}")
        return EXIT_SUCCESS

    except NotionError as e:
        print(f"Error: {e}", file=sys.stderr)
        return EXIT_NOTION_ERROR
    except JSONParseError as e:
        print(f"JSON Error: {e}", file=sys.stderr)
        return EXIT_CLI_MISUSE


def handle_databases_schema(args: argparse.Namespace) -> int:
    """Show database schema (property names and types)."""
    try:
        api_key = args.api_key if hasattr(args, "api_key") and args.api_key else get_api_key()
        client = NotionClient(api_key=api_key)

        # Query database for one row to discover properties (don't iterate all pages)
        results_iter = query_database(client, args.database_id, page_size=1)
        first_result = next(results_iter, None)

        if not first_result:
            print("Database is empty - cannot discover schema", file=sys.stderr)
            return EXIT_SUCCESS

        # Extract property names and types
        print(f"Database Schema for {args.database_id}:")
        print("-" * 50)
        properties = first_result.properties
        for prop_name, prop_val in sorted(properties.items()):
            prop_type = prop_val.get("type", "unknown")
            marker = " (title)" if prop_type == "title" else ""
            print(f"  {prop_name}: {prop_type}{marker}")

        return EXIT_SUCCESS

    except NotionError as e:
        print(f"Error: {e}", file=sys.stderr)
        return EXIT_NOTION_ERROR


@cli_error_handler
def handle_search(args: argparse.Namespace) -> int:
    """Search across the workspace."""
    client = get_client(args)
    output = OutputHandler(args.output)
    output.set_headers(['Type', 'Title', 'ID', 'Last Edited'])

    # Map filter type for 2025 API (database -> data_source)
    filter_type = None
    if hasattr(args, 'type') and args.type:
        filter_type = 'data_source' if args.type == 'database' else args.type

    # Determine limit
    limit = None if getattr(args, 'all', False) else getattr(args, 'limit', 100)

    # Paginated search
    def fetch_page(cursor):
        body = {"page_size": 100}
        if args.query:
            body["query"] = args.query
        if filter_type:
            body["filter"] = {"value": filter_type, "property": "object"}
        if cursor:
            body["start_cursor"] = cursor
        return client.post("search", json_data=body)

    for item in paginate_with_limit(fetch_page, lambda r: r.get('results', []), limit=limit):
        obj_type = item.get('object', '')
        display_type = 'Database' if obj_type == 'data_source' else 'Page'

        output.add(
            raw=item,
            row={
                'Type': display_type,
                'Title': extract_title_from_item(item),
                'ID': item.get('id', ''),
                'Last Edited': item.get('last_edited_time', '')[:10],
            }
        )

    output.finish()

    # Warning for table output
    if args.output == 'table':
        print(
            "\n(Results via Search API - may not be exhaustive)",
            file=sys.stderr
        )

    return EXIT_SUCCESS


@cli_error_handler
def handle_databases_list(args: argparse.Namespace) -> int:
    """List accessible databases."""
    client = get_client(args)
    output = OutputHandler(args.output)
    output.set_headers(['Title', 'ID', 'Last Edited', 'URL'])

    limit = None if getattr(args, 'all', False) else getattr(args, 'limit', 100)

    def fetch_page(cursor):
        body = {
            "page_size": 100,
            "filter": {"value": "data_source", "property": "object"},
        }
        if cursor:
            body["start_cursor"] = cursor
        return client.post("search", json_data=body)

    count = 0
    for db in paginate_with_limit(fetch_page, lambda r: r.get('results', []), limit=limit):
        count += 1
        output.add(
            raw=db,
            row={
                'Title': extract_title_from_item(db),
                'ID': db.get('id', ''),
                'Last Edited': db.get('last_edited_time', '')[:10],
                'URL': db.get('url', ''),
            }
        )

    output.finish()

    if args.output == 'table':
        print(f"\n({count} databases found via Search API)", file=sys.stderr)

    return EXIT_SUCCESS


@cli_error_handler
def handle_pages_get(args: argparse.Namespace) -> int:
    """Get page metadata and properties."""
    client = get_client(args)
    output = OutputHandler(args.output)

    page_id = normalize_id(args.page_id)
    page = client.get(f'pages/{page_id}')

    if args.output == 'table':
        output.set_headers(['Property', 'Type', 'Value'])

        # Basic metadata
        output.add(raw=page, row={
            'Property': '(id)',
            'Type': 'id',
            'Value': page.get('id', ''),
        })
        output.add(raw=page, row={
            'Property': '(created)',
            'Type': 'timestamp',
            'Value': page.get('created_time', ''),
        })
        output.add(raw=page, row={
            'Property': '(last_edited)',
            'Type': 'timestamp',
            'Value': page.get('last_edited_time', ''),
        })

        # Properties
        for name, prop in page.get('properties', {}).items():
            output.add(raw=page, row={
                'Property': name,
                'Type': prop.get('type', ''),
                'Value': format_property_value(prop)[:100],
            })
    else:
        output.add(raw=page)

    output.finish()
    return EXIT_SUCCESS


@cli_error_handler
def handle_pages_read(args: argparse.Namespace) -> int:
    """Display page content as human-readable text."""
    client = get_client(args)

    page_id = normalize_id(args.page_id)

    # Get page metadata
    page = client.get(f'pages/{page_id}')

    title = extract_title_from_item(page)
    print(f"# {title}\n")

    # Properties (optional)
    if getattr(args, 'with_properties', False):
        print("## Properties\n")
        for name, prop in page.get('properties', {}).items():
            value = format_property_value(prop)
            if value:
                print(f"- **{name}:** {value}")
        print()

    # Render blocks
    max_depth = getattr(args, 'max_depth', 10)
    renderer = BlockRenderer()

    for block, depth in paginate_blocks(client, page_id, recursive=True, max_depth=max_depth):
        line = renderer.render(block, depth)
        if line is not None:
            print(line)

    return EXIT_SUCCESS


# =============================================================================
# Projects Command Handlers
# =============================================================================


@cli_error_handler
def handle_projects_create(args: argparse.Namespace) -> int:
    """Create a new project database with the standard schema."""
    client = get_client(args)

    db = create_project_database(client, args.parent_page, args.title)

    # Output based on format
    if args.output == "json":
        print(json.dumps({"id": db.id, "url": db.raw.get("url", "")}, indent=2))
    else:
        print(f"Created project database: {db.id}")
        if db.raw.get("url"):
            print(f"URL: {db.raw['url']}")

    return EXIT_SUCCESS


@cli_error_handler
def handle_projects_add_ticket(args: argparse.Namespace) -> int:
    """Add a single ticket to a project database."""
    client = get_client(args)

    ticket = TicketData(
        title=args.title,
        description=args.description or "",
        acceptance_criteria=args.criteria or "",
        validation_approach=args.validation or "",
        dependencies=args.dependencies or "",
        size=args.size,
        agent_profile=args.agent,
    )

    page = add_ticket(client, args.database_id, ticket)

    # Extract the assigned ticket ID
    ticket_id_prop = page.properties.get("Ticket ID", {})
    ticket_id = ""
    if ticket_id_prop.get("type") == "rich_text":
        rich_text = ticket_id_prop.get("rich_text", [])
        if rich_text:
            ticket_id = rich_text[0].get("plain_text", "")

    if args.output == "json":
        print(json.dumps({
            "page_id": page.id,
            "ticket_id": ticket_id,
            "url": page.raw.get("url", ""),
        }, indent=2))
    else:
        print(f"Created ticket: {ticket_id}")
        print(f"Page ID: {page.id}")
        if page.raw.get("url"):
            print(f"URL: {page.raw['url']}")

    return EXIT_SUCCESS


@cli_error_handler
def handle_projects_import_tickets(args: argparse.Namespace) -> int:
    """Bulk import tickets from JSON file."""
    client = get_client(args)

    # Parse JSON input
    file_arg = args.file
    try:
        if file_arg == "-":
            tickets_data = json.load(sys.stdin)
        elif file_arg.startswith("@"):
            filepath = file_arg[1:]
            with open(filepath) as f:
                tickets_data = json.load(f)
        else:
            with open(file_arg) as f:
                tickets_data = json.load(f)
    except FileNotFoundError:
        print(f"Error: File not found: {file_arg}", file=sys.stderr)
        return EXIT_CLI_MISUSE
    except json.JSONDecodeError as e:
        print(f"Error: Invalid JSON: {e}", file=sys.stderr)
        return EXIT_CLI_MISUSE

    if not isinstance(tickets_data, list):
        print("Error: JSON must be an array of tickets", file=sys.stderr)
        return EXIT_CLI_MISUSE

    pages = import_tickets(client, args.database_id, tickets_data)

    # Output results
    results = []
    for page in pages:
        ticket_id_prop = page.properties.get("Ticket ID", {})
        ticket_id = ""
        if ticket_id_prop.get("type") == "rich_text":
            rich_text = ticket_id_prop.get("rich_text", [])
            if rich_text:
                ticket_id = rich_text[0].get("plain_text", "")

        results.append({
            "page_id": page.id,
            "ticket_id": ticket_id,
        })

    if args.output == "json":
        print(json.dumps(results, indent=2))
    else:
        print(f"Imported {len(pages)} tickets:")
        for r in results:
            print(f"  {r['ticket_id']}: {r['page_id']}")

    return EXIT_SUCCESS


@cli_error_handler
def handle_projects_update_status(args: argparse.Namespace) -> int:
    """Update a ticket's status."""
    client = get_client(args)

    page = update_ticket_status(
        client,
        args.page_id,
        args.status,
        review_notes=args.review_notes,
    )

    if args.output == "json":
        print(json.dumps({
            "page_id": page.id,
            "status": args.status,
        }, indent=2))
    else:
        print(f"Updated {args.page_id} to '{args.status}'")

    return EXIT_SUCCESS


@cli_error_handler
def handle_projects_progress(args: argparse.Namespace) -> int:
    """Display project progress summary."""
    client = get_client(args)

    progress = get_project_progress(client, args.database_id)

    if args.output == "json":
        print(json.dumps({
            "database_id": progress.database_id,
            "title": progress.database_title,
            "total": progress.total,
            "by_status": progress.by_status,
            "tickets": progress.tickets_by_status,
        }, indent=2))
    else:
        # Table format output
        print(f"Project: {progress.database_title}")
        print()
        print("Status Summary:")
        for status in STATUSES:
            count = progress.by_status.get(status, 0)
            print(f"  {status:<12} │ {count}")
        print("  " + "─" * 16)
        print(f"  {'Total':<12} │ {progress.total}")

        # Show in-progress and in-review tickets
        for show_status in ["In Progress", "In Review"]:
            tickets = progress.tickets_by_status.get(show_status, [])
            if tickets:
                print()
                print(f"{show_status}:")
                for t in tickets:
                    print(f"  {t['ticket_id']:<10} │ {t['title'][:40]:<40} │ {t['agent']:<10} │ {t['size']}")

    return EXIT_SUCCESS


@cli_error_handler
def handle_projects_list(args: argparse.Namespace) -> int:
    """List tickets with optional filtering."""
    client = get_client(args)
    output = OutputHandler(args.output)
    output.set_headers(['Ticket ID', 'Title', 'Status', 'Size', 'Agent'])

    for ticket in list_tickets(
        client,
        args.database_id,
        status_filter=args.status,
        size_filter=args.size,
    ):
        output.add(
            raw=ticket,
            row={
                'Ticket ID': ticket['ticket_id'],
                'Title': ticket['title'][:50],
                'Status': ticket['status'],
                'Size': ticket['size'],
                'Agent': ticket['agent'],
            }
        )

    output.finish()
    return EXIT_SUCCESS


# =============================================================================
# Parser Construction
# =============================================================================


def create_parser() -> argparse.ArgumentParser:
    """
    Create the main argument parser with all subcommands.

    Returns:
        Configured ArgumentParser instance.
    """
    parser = argparse.ArgumentParser(
        prog="notion",
        description="CLI for the Notion API",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  notion pages get <page_id>
  notion pages create --json '{"parent": {...}, "properties": {...}}'
  notion databases query <database_id> --json '{"filter": {...}}'
  notion blocks children <block_id> --recursive
  notion search --query "meeting notes" --filter-type page
  notion users me
  notion comments create --page-id <id> --text "Hello"
""",
    )

    # Global options
    parser.add_argument(
        "--api-key",
        metavar="KEY",
        help="Notion API key (or set NOTION_API_KEY env var)",
    )
    parser.add_argument(
        "-o",
        "--output",
        choices=["json", "jsonl", "table", "markdown"],
        default="json",
        help="Output format (default: json)",
    )
    parser.add_argument(
        "-v",
        "--verbose",
        action="store_true",
        help="Enable verbose/debug output",
    )
    parser.add_argument(
        "-q",
        "--quiet",
        action="store_true",
        help="Suppress non-essential output",
    )
    parser.add_argument(
        "--version",
        action="version",
        version=f"%(prog)s {__version__}",
    )

    # Create subparsers for resources
    subparsers = parser.add_subparsers(
        title="commands",
        dest="command",
        metavar="<command>",
    )

    # Pages subcommand
    _add_pages_parser(subparsers)

    # Databases subcommand
    _add_databases_parser(subparsers)

    # Blocks subcommand
    _add_blocks_parser(subparsers)

    # Users subcommand
    _add_users_parser(subparsers)

    # Search subcommand
    _add_search_parser(subparsers)

    # Comments subcommand
    _add_comments_parser(subparsers)

    # Projects subcommand
    _add_projects_parser(subparsers)

    return parser


def _add_pages_parser(subparsers: argparse._SubParsersAction) -> None:
    """Add pages subcommand and its sub-subcommands."""
    pages_parser = subparsers.add_parser(
        "pages",
        help="Work with Notion pages",
        description="Create, read, update, and archive Notion pages.",
    )
    pages_subparsers = pages_parser.add_subparsers(
        title="page commands",
        dest="subcommand",
        metavar="<subcommand>",
    )

    # pages get
    pages_get = pages_subparsers.add_parser(
        "get",
        help="Get page metadata and properties",
        description="Retrieve a page by ID. Accepts UUID or Notion URL.",
    )
    pages_get.add_argument(
        "page_id",
        help="The page ID or URL to retrieve",
    )
    pages_get.set_defaults(handler=handle_pages_get)

    # pages read
    pages_read = pages_subparsers.add_parser(
        "read",
        help="Display page content as text",
        description="Display page content as human-readable text.",
    )
    pages_read.add_argument(
        "page_id",
        help="The page ID or URL to read",
    )
    pages_read.add_argument(
        "--with-properties",
        action="store_true",
        help="Include page properties at the top",
    )
    pages_read.add_argument(
        "--max-depth",
        type=int,
        default=10,
        help="Maximum nesting depth to traverse (default: 10)",
    )
    pages_read.set_defaults(handler=handle_pages_read)

    # pages create
    pages_create = pages_subparsers.add_parser(
        "create",
        help="Create a new page",
    )
    add_json_input_args(pages_create)
    pages_create.set_defaults(handler=not_implemented_handler)

    # pages update
    pages_update = pages_subparsers.add_parser(
        "update",
        help="Update an existing page",
    )
    pages_update.add_argument("page_id", help="The page ID to update")
    add_json_input_args(pages_update)
    pages_update.set_defaults(handler=not_implemented_handler)

    # pages archive
    pages_archive = pages_subparsers.add_parser(
        "archive",
        help="Archive a page",
    )
    pages_archive.add_argument("page_id", help="The page ID to archive")
    pages_archive.set_defaults(handler=not_implemented_handler)

    # pages create-in-db
    pages_create_in_db = pages_subparsers.add_parser(
        "create-in-db",
        help="Create a page in a database with auto title discovery",
        description="Create a page in a database. Automatically discovers the title property name.",
    )
    pages_create_in_db.add_argument("database_id", help="The database ID to create the page in")
    pages_create_in_db.add_argument("--title", required=True, help="The page title")
    add_json_input_args(pages_create_in_db)  # Optional extra properties
    pages_create_in_db.set_defaults(handler=handle_pages_create_in_db)

    pages_parser.set_defaults(handler=not_implemented_handler)


def _add_databases_parser(subparsers: argparse._SubParsersAction) -> None:
    """Add databases subcommand and its sub-subcommands."""
    databases_parser = subparsers.add_parser(
        "databases",
        help="Work with Notion databases",
        description="Create, read, update, and query Notion databases.",
    )
    databases_subparsers = databases_parser.add_subparsers(
        title="database commands",
        dest="subcommand",
        metavar="<subcommand>",
    )

    # databases get
    db_get = databases_subparsers.add_parser(
        "get",
        help="Retrieve a database by ID",
    )
    db_get.add_argument("database_id", help="The database ID to retrieve")
    db_get.set_defaults(handler=not_implemented_handler)

    # databases create
    db_create = databases_subparsers.add_parser(
        "create",
        help="Create a new database",
    )
    add_json_input_args(db_create)
    db_create.set_defaults(handler=not_implemented_handler)

    # databases update
    db_update = databases_subparsers.add_parser(
        "update",
        help="Update an existing database",
    )
    db_update.add_argument("database_id", help="The database ID to update")
    add_json_input_args(db_update)
    db_update.set_defaults(handler=not_implemented_handler)

    # databases query
    db_query = databases_subparsers.add_parser(
        "query",
        help="Query a database",
    )
    db_query.add_argument("database_id", help="The database ID to query")
    add_json_input_args(db_query)
    db_query.set_defaults(handler=not_implemented_handler)

    # databases schema
    db_schema = databases_subparsers.add_parser(
        "schema",
        help="Show database schema (property names and types)",
        description="Query a database row to discover property names and types.",
    )
    db_schema.add_argument("database_id", help="The database ID to inspect")
    db_schema.set_defaults(handler=handle_databases_schema)

    # databases list
    db_list = databases_subparsers.add_parser(
        "list",
        help="List databases visible to your integration",
        description="List databases (data sources) visible to your integration. "
                    "Uses the Search API internally.",
    )
    db_list.add_argument(
        "--limit",
        type=int,
        default=100,
        help="Maximum results (default: 100)",
    )
    db_list.add_argument(
        "--all",
        action="store_true",
        help="Return all results (no limit)",
    )
    db_list.set_defaults(handler=handle_databases_list)

    databases_parser.set_defaults(handler=not_implemented_handler)


def _add_blocks_parser(subparsers: argparse._SubParsersAction) -> None:
    """Add blocks subcommand and its sub-subcommands."""
    blocks_parser = subparsers.add_parser(
        "blocks",
        help="Work with Notion blocks",
        description="Read, update, delete blocks and manage block children.",
    )
    blocks_subparsers = blocks_parser.add_subparsers(
        title="block commands",
        dest="subcommand",
        metavar="<subcommand>",
    )

    # blocks get
    blocks_get = blocks_subparsers.add_parser(
        "get",
        help="Retrieve a block by ID",
    )
    blocks_get.add_argument("block_id", help="The block ID to retrieve")
    blocks_get.set_defaults(handler=not_implemented_handler)

    # blocks update
    blocks_update = blocks_subparsers.add_parser(
        "update",
        help="Update an existing block",
    )
    blocks_update.add_argument("block_id", help="The block ID to update")
    add_json_input_args(blocks_update)
    blocks_update.set_defaults(handler=not_implemented_handler)

    # blocks delete
    blocks_delete = blocks_subparsers.add_parser(
        "delete",
        help="Delete a block",
    )
    blocks_delete.add_argument("block_id", help="The block ID to delete")
    blocks_delete.set_defaults(handler=not_implemented_handler)

    # blocks children
    blocks_children = blocks_subparsers.add_parser(
        "children",
        help="List children of a block",
    )
    blocks_children.add_argument("block_id", help="The parent block ID")
    blocks_children.add_argument(
        "--recursive",
        action="store_true",
        help="Recursively fetch all nested children",
    )
    blocks_children.set_defaults(handler=not_implemented_handler)

    # blocks append
    blocks_append = blocks_subparsers.add_parser(
        "append",
        help="Append children to a block",
    )
    blocks_append.add_argument("block_id", help="The parent block ID")
    add_json_input_args(blocks_append)
    blocks_append.set_defaults(handler=not_implemented_handler)

    blocks_parser.set_defaults(handler=not_implemented_handler)


def _add_users_parser(subparsers: argparse._SubParsersAction) -> None:
    """Add users subcommand and its sub-subcommands."""
    users_parser = subparsers.add_parser(
        "users",
        help="Work with Notion users",
        description="List users, get user info, or get current bot user.",
    )
    users_subparsers = users_parser.add_subparsers(
        title="user commands",
        dest="subcommand",
        metavar="<subcommand>",
    )

    # users list
    users_list = users_subparsers.add_parser(
        "list",
        help="List all users in the workspace",
    )
    users_list.set_defaults(handler=not_implemented_handler)

    # users get
    users_get = users_subparsers.add_parser(
        "get",
        help="Retrieve a user by ID",
    )
    users_get.add_argument("user_id", help="The user ID to retrieve")
    users_get.set_defaults(handler=not_implemented_handler)

    # users me
    users_me = users_subparsers.add_parser(
        "me",
        help="Get the current bot user",
    )
    users_me.set_defaults(handler=not_implemented_handler)

    users_parser.set_defaults(handler=not_implemented_handler)


def _add_search_parser(subparsers: argparse._SubParsersAction) -> None:
    """Add search subcommand."""
    search_parser = subparsers.add_parser(
        "search",
        help="Search pages and databases",
        description="Search pages and databases shared with your integration. "
                    "Note: Results may not include very recently created items.",
    )
    search_parser.add_argument(
        "query",
        nargs="?",
        default="",
        help="Search query (optional - omit to list all)",
    )
    search_parser.add_argument(
        "--type",
        dest="type",
        choices=["page", "database"],
        help="Filter by object type",
    )
    search_parser.add_argument(
        "--limit",
        type=int,
        default=100,
        help="Maximum results (default: 100)",
    )
    search_parser.add_argument(
        "--all",
        action="store_true",
        help="Return all results (no limit)",
    )
    add_json_input_args(search_parser)
    search_parser.set_defaults(handler=handle_search)


def _add_comments_parser(subparsers: argparse._SubParsersAction) -> None:
    """Add comments subcommand and its sub-subcommands."""
    comments_parser = subparsers.add_parser(
        "comments",
        help="Work with Notion comments",
        description="List and create comments on pages and discussions.",
    )
    comments_subparsers = comments_parser.add_subparsers(
        title="comment commands",
        dest="subcommand",
        metavar="<subcommand>",
    )

    # comments list
    comments_list = comments_subparsers.add_parser(
        "list",
        help="List comments on a page or block",
    )
    comments_list.add_argument(
        "--page-id",
        metavar="ID",
        help="Page ID to list comments for",
    )
    comments_list.add_argument(
        "--block-id",
        metavar="ID",
        help="Block ID to list comments for",
    )
    comments_list.set_defaults(handler=not_implemented_handler)

    # comments create
    comments_create = comments_subparsers.add_parser(
        "create",
        help="Create a new comment",
    )
    comments_create.add_argument(
        "--page-id",
        metavar="ID",
        help="Page ID to comment on (for new discussion)",
    )
    comments_create.add_argument(
        "--discussion-id",
        metavar="ID",
        help="Discussion ID to reply to",
    )
    comments_create.add_argument(
        "--text",
        metavar="TEXT",
        help="Plain text comment content",
    )
    add_json_input_args(comments_create)
    comments_create.set_defaults(handler=not_implemented_handler)

    comments_parser.set_defaults(handler=not_implemented_handler)


def _add_projects_parser(subparsers: argparse._SubParsersAction) -> None:
    """Add projects subcommand and its sub-subcommands."""
    projects_parser = subparsers.add_parser(
        "projects",
        help="Work with project task databases",
        description="Create and manage project databases with standardized schemas "
                    "for the Planning Agent workflow. Supports ticket tracking, "
                    "bulk imports, and progress monitoring.",
    )
    projects_subparsers = projects_parser.add_subparsers(
        title="project commands",
        dest="subcommand",
        metavar="<subcommand>",
    )

    # projects create
    projects_create = projects_subparsers.add_parser(
        "create",
        help="Create a new project database",
        description="Create a new project database with the standard schema "
                    "(Title, Ticket ID, Description, Acceptance Criteria, etc.).",
    )
    projects_create.add_argument(
        "title",
        help="Project name/title",
    )
    projects_create.add_argument(
        "--parent-page",
        required=True,
        metavar="ID",
        help="Parent page ID where the database will be created",
    )
    projects_create.set_defaults(handler=handle_projects_create)

    # projects add-ticket
    projects_add_ticket = projects_subparsers.add_parser(
        "add-ticket",
        help="Add a single ticket to a project",
        description="Add a ticket with auto-generated ID (PROJ-001, PROJ-002, etc.).",
    )
    projects_add_ticket.add_argument(
        "database_id",
        help="Project database ID",
    )
    projects_add_ticket.add_argument(
        "title",
        help="Ticket title",
    )
    projects_add_ticket.add_argument(
        "--description",
        metavar="TEXT",
        help="What is being built",
    )
    projects_add_ticket.add_argument(
        "--criteria",
        metavar="TEXT",
        help="Acceptance criteria - how success is verified",
    )
    projects_add_ticket.add_argument(
        "--validation",
        metavar="TEXT",
        help="Validation approach - tests, checks, assertions",
    )
    projects_add_ticket.add_argument(
        "--size",
        choices=SIZES,
        default="M",
        help="T-shirt size (default: M)",
    )
    projects_add_ticket.add_argument(
        "--agent",
        choices=AGENT_PROFILES,
        default="Full-Stack",
        help="Agent profile (default: Full-Stack)",
    )
    projects_add_ticket.add_argument(
        "--dependencies",
        metavar="IDs",
        help="Comma-separated ticket IDs (e.g., PROJ-001,PROJ-002)",
    )
    projects_add_ticket.set_defaults(handler=handle_projects_add_ticket)

    # projects import-tickets
    projects_import = projects_subparsers.add_parser(
        "import-tickets",
        help="Bulk import tickets from JSON",
        description="Import tickets from JSON file (matches Planning Agent output). "
                    "Ticket IDs are auto-generated sequentially.",
    )
    projects_import.add_argument(
        "database_id",
        help="Project database ID",
    )
    projects_import.add_argument(
        "--file",
        required=True,
        metavar="PATH",
        help="JSON file path, @file.json, or - for stdin",
    )
    projects_import.set_defaults(handler=handle_projects_import_tickets)

    # projects update-status
    projects_status = projects_subparsers.add_parser(
        "update-status",
        help="Update a ticket's status",
        description="Quick status update for a ticket.",
    )
    projects_status.add_argument(
        "page_id",
        help="Ticket page ID",
    )
    projects_status.add_argument(
        "--status",
        required=True,
        choices=STATUSES,
        help="New status",
    )
    projects_status.add_argument(
        "--review-notes",
        metavar="TEXT",
        help="Optional review notes",
    )
    projects_status.set_defaults(handler=handle_projects_update_status)

    # projects progress
    projects_progress = projects_subparsers.add_parser(
        "progress",
        help="View project progress summary",
        description="Show counts by status and list tickets in progress.",
    )
    projects_progress.add_argument(
        "database_id",
        help="Project database ID",
    )
    projects_progress.set_defaults(handler=handle_projects_progress)

    # projects list
    projects_list = projects_subparsers.add_parser(
        "list",
        help="List tickets with optional filtering",
        description="List all tickets with optional status and size filters.",
    )
    projects_list.add_argument(
        "database_id",
        help="Project database ID",
    )
    projects_list.add_argument(
        "--status",
        choices=STATUSES,
        help="Filter by status",
    )
    projects_list.add_argument(
        "--size",
        choices=SIZES,
        help="Filter by size",
    )
    projects_list.set_defaults(handler=handle_projects_list)

    projects_parser.set_defaults(handler=not_implemented_handler)


# =============================================================================
# Logging Setup
# =============================================================================


def setup_logging(verbose: bool = False, quiet: bool = False) -> None:
    """
    Configure logging based on verbosity flags.

    Args:
        verbose: If True, set level to DEBUG.
        quiet: If True, suppress non-essential output.
    """
    if quiet:
        level = logging.WARNING
    elif verbose:
        level = logging.DEBUG
    else:
        level = logging.INFO

    logging.basicConfig(
        level=level,
        format="%(levelname)s: %(message)s" if not verbose else "%(levelname)s [%(name)s]: %(message)s",
        stream=sys.stderr,
    )


# =============================================================================
# Main Entry Point
# =============================================================================


def main(args: Optional[list[str]] = None) -> int:
    """
    Main entry point for the Notion CLI.

    Args:
        args: Command line arguments (defaults to sys.argv[1:]).

    Returns:
        Exit code.
    """
    parser = create_parser()
    parsed = parser.parse_args(args)

    # Setup logging based on flags
    setup_logging(
        verbose=getattr(parsed, "verbose", False),
        quiet=getattr(parsed, "quiet", False),
    )

    try:
        # If no command provided, show help
        if not parsed.command:
            parser.print_help()
            return EXIT_SUCCESS

        # If command has subcommand requirement but none provided
        if hasattr(parsed, "subcommand") and parsed.subcommand is None:
            # Find the subparser for this command and print its help
            for action in parser._subparsers._actions:
                if isinstance(action, argparse._SubParsersAction):
                    if parsed.command in action.choices:
                        action.choices[parsed.command].print_help()
                        return EXIT_SUCCESS

        # Dispatch to handler
        if hasattr(parsed, "handler"):
            return parsed.handler(parsed)

        # Fallback: no handler set
        print("Not implemented", file=sys.stderr)
        return EXIT_SUCCESS

    except CLIError as e:
        print(f"Error: {e}", file=sys.stderr)
        return e.exit_code
    except NotionError as e:
        print(f"Notion API Error: {e}", file=sys.stderr)
        return e.exit_code
    except KeyboardInterrupt:
        print("\nInterrupted", file=sys.stderr)
        return EXIT_CLI_MISUSE
    except Exception as e:
        logger.exception("Unexpected error")
        print(f"Unexpected error: {e}", file=sys.stderr)
        return EXIT_CLI_MISUSE


if __name__ == "__main__":
    sys.exit(main())
