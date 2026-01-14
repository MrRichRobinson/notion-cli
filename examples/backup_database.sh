#!/bin/bash
#
# backup_database.sh - Export a Notion database to JSON
#
# This script queries a Notion database and exports all entries to a JSON file.
# Useful for backups, data migration, or offline analysis.
#
# Usage:
#   ./backup_database.sh <database_id> [output_file]
#
# Examples:
#   ./backup_database.sh abc123def456
#   ./backup_database.sh abc123def456 my_backup.json
#   ./backup_database.sh abc123def456 backups/$(date +%Y%m%d).json
#
# Requirements:
#   - NOTION_API_KEY environment variable set
#   - notion CLI installed and in PATH
#   - jq (optional, for pretty formatting)
#

set -e

# ============================================================================
# Configuration
# ============================================================================

DATABASE_ID="${1:-}"
OUTPUT_FILE="${2:-backup_$(date +%Y%m%d_%H%M%S).json}"
TEMP_FILE=$(mktemp)

# ============================================================================
# Functions
# ============================================================================

usage() {
    echo "Usage: $0 <database_id> [output_file]"
    echo ""
    echo "Arguments:"
    echo "  database_id   The Notion database ID to backup"
    echo "  output_file   Output JSON file (default: backup_YYYYMMDD_HHMMSS.json)"
    echo ""
    echo "Environment:"
    echo "  NOTION_API_KEY   Your Notion integration API key (required)"
    echo ""
    echo "Examples:"
    echo "  $0 abc123def456"
    echo "  $0 abc123def456 tasks_backup.json"
    exit 1
}

check_requirements() {
    if ! command -v notion &> /dev/null; then
        echo "Error: notion CLI not found. Install with: pip install notion-cli" >&2
        exit 1
    fi

    if [ -z "$NOTION_API_KEY" ]; then
        echo "Error: NOTION_API_KEY environment variable not set" >&2
        exit 1
    fi

    if [ -z "$DATABASE_ID" ]; then
        usage
    fi
}

verify_access() {
    echo "Verifying database access..."
    if ! notion databases get "$DATABASE_ID" > /dev/null 2>&1; then
        echo "Error: Cannot access database $DATABASE_ID" >&2
        echo "Ensure the database is shared with your integration." >&2
        exit 1
    fi
}

backup_database() {
    local db_id="$1"
    local output="$2"

    echo "Starting backup of database: $db_id"
    echo "Output file: $output"
    echo ""

    # Get database metadata
    echo "Fetching database metadata..."
    local db_info
    db_info=$(notion databases get "$db_id")

    # Extract title for logging
    local db_title
    db_title=$(echo "$db_info" | jq -r '.title[0].text.content // "Untitled"' 2>/dev/null || echo "Untitled")
    echo "Database: $db_title"

    # Query all entries
    echo "Querying database entries..."
    local entries
    entries=$(notion databases query "$db_id")

    # Count entries
    local count
    count=$(echo "$entries" | jq -r 'if type == "array" then length else 1 end' 2>/dev/null || echo "unknown")
    echo "Found $count entries"

    # Build backup object
    echo "Building backup..."
    local backup_json
    backup_json=$(cat <<EOF
{
  "backup_metadata": {
    "database_id": "$db_id",
    "database_title": "$db_title",
    "backup_timestamp": "$(date -u +%Y-%m-%dT%H:%M:%SZ)",
    "entry_count": $count,
    "notion_cli_version": "$(notion --version 2>/dev/null | head -1 || echo 'unknown')"
  },
  "database": $db_info,
  "entries": $entries
}
EOF
)

    # Pretty-print if jq is available, otherwise write raw
    if command -v jq &> /dev/null; then
        echo "$backup_json" | jq '.' > "$output"
    else
        echo "$backup_json" > "$output"
    fi

    echo ""
    echo "Backup complete!"
    echo "  File: $output"
    echo "  Size: $(ls -lh "$output" | awk '{print $5}')"
}

# ============================================================================
# Main
# ============================================================================

cleanup() {
    rm -f "$TEMP_FILE"
}
trap cleanup EXIT

check_requirements
verify_access
backup_database "$DATABASE_ID" "$OUTPUT_FILE"
