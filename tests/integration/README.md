# Integration Tests

This directory contains integration tests that run against the real Notion API.
These tests are opt-in and skipped by default.

## Prerequisites

### 1. Create a Notion Integration

1. Go to [https://www.notion.so/my-integrations](https://www.notion.so/my-integrations)
2. Click "New integration"
3. Give it a name (e.g., "CLI Integration Tests")
4. Select the workspace you want to use for testing
5. Click "Submit"
6. Copy the "Internal Integration Token" (starts with `secret_`)

### 2. Configure Integration Capabilities

In the integration settings, ensure the following capabilities are enabled:

**Content Capabilities:**
- Read content
- Update content
- Insert content

**User Capabilities:**
- Read user information (including email addresses)

**Comment Capabilities:**
- Read comments
- Create comments

### 3. Share Test Resources with the Integration

The integration needs explicit access to pages and databases used in tests.

1. **Create a test page** in your workspace for integration tests
2. **Create a test database** (can be inline in the test page)
3. **Share with integration**: Click "..." menu > "Add connections" > Select your integration

### 4. Set Environment Variables

Set the following environment variables before running tests:

```bash
# Required: Your integration token
export NOTION_API_KEY="secret_your_integration_token_here"

# Required for page tests: ID of a page the integration can read
export NOTION_TEST_PAGE_ID="your-test-page-id"

# Required for database tests: ID of a database the integration can query
export NOTION_TEST_DATABASE_ID="your-test-database-id"

# Required for CRUD tests: ID of a page where new pages can be created
export NOTION_TEST_PARENT_PAGE_ID="your-parent-page-id"
```

**Finding Page/Database IDs:**
- Open the page or database in Notion
- Copy the URL: `https://www.notion.so/Your-Page-Title-abc123def456...`
- The ID is the 32-character hex string at the end (can include hyphens)

## Running Integration Tests

### Run only integration tests

```bash
pytest -m integration
```

### Run all tests except integration tests (default behavior)

```bash
pytest -m "not integration"
```

### Run all tests (unit + integration)

```bash
pytest
```

Note: Integration tests will be skipped if `NOTION_API_KEY` is not set.

### Run with verbose output

```bash
pytest -m integration -v
```

### Run a specific test

```bash
pytest -m integration tests/integration/test_e2e.py::TestPagesCRUD::test_pages_crud_cycle
```

## Test Structure

- `conftest.py` - Pytest fixtures for integration tests
  - Auto-skip when `NOTION_API_KEY` is not set
  - Session-scoped `notion_client` fixture
  - Fixtures for test resource IDs

- `test_e2e.py` - End-to-end tests
  - Page CRUD operations
  - Database queries via data sources
  - Block tree traversal
  - Workspace search
  - User list and retrieval
  - Error handling verification

## Best Practices

1. **Use dedicated test resources**: Create pages/databases specifically for testing
2. **Don't use production data**: Integration tests may create, modify, or archive content
3. **Clean up**: Tests should clean up resources they create (archive pages, etc.)
4. **Rate limiting**: The client handles rate limiting, but avoid running tests in tight loops
5. **CI/CD**: Store `NOTION_API_KEY` as a secret in your CI/CD environment

## Troubleshooting

### "Integration tests require NOTION_API_KEY"

Set the `NOTION_API_KEY` environment variable with your integration token.

### "NOTION_TEST_PAGE_ID environment variable not set"

Set the required test resource IDs. See "Set Environment Variables" above.

### 401 Unauthorized errors

- Verify your API key is correct and not expired
- Check that the integration is still active in Notion settings

### 404 Not Found errors

- Verify the page/database IDs are correct
- Ensure the resources are shared with your integration

### 403 Forbidden errors

- Check integration capabilities (read/write permissions)
- Verify the resource is shared with the integration
