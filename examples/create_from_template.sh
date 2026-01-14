#!/bin/bash
#
# create_from_template.sh - Create Notion pages from a template
#
# This script creates new pages in a Notion database using a template file.
# The template can include variable substitution for dynamic content.
#
# Usage:
#   ./create_from_template.sh <template_file> [--title "Page Title"] [--var KEY=VALUE]
#
# Examples:
#   ./create_from_template.sh templates/task.json --title "New Task"
#   ./create_from_template.sh templates/meeting.json --title "Team Standup" --var DATE="2025-01-15"
#   ./create_from_template.sh templates/project.json --var PROJECT="Alpha" --var OWNER="John"
#
# Template Format:
#   JSON file with Notion page creation payload. Use {{VARIABLE}} for substitution.
#
# Requirements:
#   - NOTION_API_KEY environment variable set
#   - notion CLI installed and in PATH
#

set -e

# ============================================================================
# Configuration
# ============================================================================

TEMPLATE_FILE=""
TITLE=""
declare -A VARIABLES

# ============================================================================
# Functions
# ============================================================================

usage() {
    cat << 'EOF'
Usage: create_from_template.sh <template_file> [options]

Arguments:
  template_file     Path to JSON template file

Options:
  --title "text"    Set the page title (substitutes {{TITLE}})
  --var KEY=VALUE   Set a template variable (can be used multiple times)
  --dry-run         Show the JSON that would be sent without creating the page
  --help            Show this help message

Template Variables:
  Templates can include {{VARIABLE}} placeholders that get substituted.
  Built-in variables:
    {{TITLE}}       Page title (from --title)
    {{DATE}}        Current date (YYYY-MM-DD)
    {{DATETIME}}    Current date and time (ISO 8601)
    {{TIMESTAMP}}   Unix timestamp

Examples:
  # Create task from template
  ./create_from_template.sh task.json --title "Fix login bug"

  # Create meeting notes with custom date
  ./create_from_template.sh meeting.json --title "Standup" --var DATE="2025-01-15"

  # Multiple variables
  ./create_from_template.sh project.json --var PROJECT="Alpha" --var OWNER="John"

  # Preview without creating
  ./create_from_template.sh task.json --title "Test" --dry-run

Sample Template (task.json):
  {
    "parent": {"database_id": "your-database-id"},
    "properties": {
      "Name": {"title": [{"text": {"content": "{{TITLE}}"}}]},
      "Status": {"select": {"name": "Todo"}},
      "Created": {"date": {"start": "{{DATE}}"}}
    }
  }
EOF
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
}

parse_args() {
    if [ $# -eq 0 ]; then
        usage
    fi

    while [ $# -gt 0 ]; do
        case "$1" in
            --title)
                TITLE="$2"
                shift 2
                ;;
            --var)
                local key="${2%%=*}"
                local value="${2#*=}"
                VARIABLES["$key"]="$value"
                shift 2
                ;;
            --dry-run)
                DRY_RUN=1
                shift
                ;;
            --help|-h)
                usage
                ;;
            -*)
                echo "Unknown option: $1" >&2
                usage
                ;;
            *)
                if [ -z "$TEMPLATE_FILE" ]; then
                    TEMPLATE_FILE="$1"
                else
                    echo "Unexpected argument: $1" >&2
                    usage
                fi
                shift
                ;;
        esac
    done

    if [ -z "$TEMPLATE_FILE" ]; then
        echo "Error: Template file required" >&2
        usage
    fi

    if [ ! -f "$TEMPLATE_FILE" ]; then
        echo "Error: Template file not found: $TEMPLATE_FILE" >&2
        exit 1
    fi
}

substitute_variables() {
    local content="$1"

    # Built-in variables
    content="${content//\{\{DATE\}\}/$(date +%Y-%m-%d)}"
    content="${content//\{\{DATETIME\}\}/$(date -u +%Y-%m-%dT%H:%M:%SZ)}"
    content="${content//\{\{TIMESTAMP\}\}/$(date +%s)}"

    # Title variable
    if [ -n "$TITLE" ]; then
        content="${content//\{\{TITLE\}\}/$TITLE}"
    fi

    # Custom variables
    for key in "${!VARIABLES[@]}"; do
        local value="${VARIABLES[$key]}"
        content="${content//\{\{$key\}\}/$value}"
    done

    echo "$content"
}

validate_json() {
    local json="$1"

    if command -v jq &> /dev/null; then
        if ! echo "$json" | jq '.' > /dev/null 2>&1; then
            echo "Error: Invalid JSON after variable substitution" >&2
            echo "JSON content:" >&2
            echo "$json" >&2
            exit 1
        fi
    fi
}

create_page() {
    local json="$1"

    echo "Creating page..."

    local result
    if result=$(notion pages create --json "$json" 2>&1); then
        echo "Page created successfully!"
        echo ""

        # Extract and display page ID if jq available
        if command -v jq &> /dev/null; then
            local page_id
            page_id=$(echo "$result" | jq -r '.id // empty')
            if [ -n "$page_id" ]; then
                echo "Page ID: $page_id"
                echo "URL: https://notion.so/${page_id//-/}"
            fi
        fi

        echo ""
        echo "Full response:"
        echo "$result"
    else
        echo "Error creating page:" >&2
        echo "$result" >&2
        exit 1
    fi
}

# ============================================================================
# Main
# ============================================================================

check_requirements
parse_args "$@"

# Read template
echo "Reading template: $TEMPLATE_FILE"
template_content=$(cat "$TEMPLATE_FILE")

# Substitute variables
echo "Substituting variables..."
final_json=$(substitute_variables "$template_content")

# Validate JSON
validate_json "$final_json"

# Show or create
if [ "${DRY_RUN:-0}" = "1" ]; then
    echo ""
    echo "Dry run - would create page with:"
    echo "============================================"
    if command -v jq &> /dev/null; then
        echo "$final_json" | jq '.'
    else
        echo "$final_json"
    fi
    echo "============================================"
else
    create_page "$final_json"
fi
