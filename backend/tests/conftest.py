"""Pytest configuration for backend tests."""

import os
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock
from warnings import filterwarnings

import pytest
import pytest_asyncio
from pydantic import SecretStr

# Load .env file first if it exists (for DB_EXTERNAL_PORT and other settings)
env_file = Path(__file__).parent.parent.parent / ".env"
if env_file.exists():
    with open(env_file) as f:
        for line in f:
            line = line.strip()
            if line and not line.startswith("#") and "=" in line:
                key, value = line.split("=", 1)
                if key not in os.environ:  # Don't override existing env vars
                    os.environ[key] = value

# Set test database URL before importing anything else
# Use DB_EXTERNAL_PORT from environment, fallback to 5432
db_port = os.getenv("DB_EXTERNAL_PORT", "5432")
os.environ["DATABASE_URL"] = f"postgresql+asyncpg://postgres:postgres@localhost:{db_port}/agent_test"

# Disable rate limiting for tests
os.environ["RATE_LIMIT_ENABLED"] = "false"

filterwarnings(
    "ignore",
    category=PendingDeprecationWarning,
    module="starlette.formparsers",
)


def pytest_configure(config):
    """Register custom markers."""
    config.addinivalue_line(
        "markers", "requires_db: mark test as requiring a database (skip if db unavailable)"
    )


def pytest_collection_modifyitems(config, items):
    """Auto-skip tests marked with requires_db if database is unavailable."""
    import asyncio
    import asyncpg

    # Check if database is available
    db_available = False
    db_port = int(os.getenv("DB_EXTERNAL_PORT", "5432"))
    try:
        async def check_db():
            try:
                conn = await asyncpg.connect(
                    host="localhost",
                    port=db_port,
                    user="postgres",
                    password="postgres",
                    database="agent_test",
                    timeout=2,
                )
                await conn.close()
                return True
            except Exception:
                return False

        db_available = asyncio.run(check_db())
    except Exception:
        pass

    skip_db = pytest.mark.skip(
        reason=f"Test database not available on port {db_port}. "
        f"Run: docker compose -f infra/compose/docker-compose.dev.yml up -d db"
    )

    for item in items:
        # Skip tests marked with requires_db if database is not available
        if item.get_closest_marker("requires_db") and not db_available:
            item.add_marker(skip_db)


@pytest_asyncio.fixture(scope="function")
async def setup_test_database():
    """Set up test database for tests that need it.

    Not autouse - tests must explicitly request this fixture if they need a real database.
    """
    from backend.memory import close_db, init_db

    # Initialize database tables
    await init_db()

    yield

    # Clean up
    await close_db()


@pytest_asyncio.fixture
async def clean_database():
    """Clean database between tests.

    This fixture is not autouse. Tests that need database cleaning should request it explicitly.
    """
    from sqlalchemy import text

    from backend.memory.database import get_session

    # Clean up data before each test
    async with get_session() as session:
        # Delete all data from all tables
        await session.execute(text("DELETE FROM chunks"))
        await session.execute(text("DELETE FROM documents"))
        await session.execute(text("DELETE FROM messages"))
        await session.execute(text("DELETE FROM sessions"))
        await session.commit()

    yield

    # Clean up after test too
    async with get_session() as session:
        await session.execute(text("DELETE FROM chunks"))
        await session.execute(text("DELETE FROM documents"))
        await session.execute(text("DELETE FROM messages"))
        await session.execute(text("DELETE FROM sessions"))
        await session.commit()


# Shared mock fixtures for unit tests


@pytest.fixture
def mock_settings():
    """Create mock settings with API key configured.

    Use this fixture in unit tests that need to mock application settings.
    """
    settings = MagicMock()
    settings.openai_api_key = SecretStr("test-api-key")
    settings.llm_provider = "openai"
    settings.llm_model = "gpt-4o-mini"
    settings.llm_temperature = 0.7
    settings.llm_timeout = 30
    settings.llm_max_tokens = 1000
    settings.llm_max_retries = 3
    settings.memory_max_tokens = 4000
    settings.memory_max_turns = 10
    settings.environment = "testing"
    settings.tools_enabled = True
    settings.web_search_enabled = True
    settings.tools_max_iterations = 5
    return settings


@pytest.fixture
def mock_memory_store():
    """Create a mock memory store.

    Use this fixture in unit tests that need to mock the memory store.
    """
    mock_store = AsyncMock()
    mock_store.get_or_create_session = AsyncMock()
    mock_store.get_messages = AsyncMock(return_value=[])
    mock_store.add_message = AsyncMock()
    return mock_store


@pytest.fixture
def mock_llm_response():
    """Create a mock LLM response.

    Use this fixture in unit tests that need a standard mocked LLM response.
    """
    from backend.providers.base import LLMResponse, LLMUsage

    return LLMResponse(
        content="Hello! How can I help you?",
        model="gpt-4o-mini",
        finish_reason="stop",
        usage=LLMUsage(prompt_tokens=10, completion_tokens=8, total_tokens=18),
        provider="openai",
        latency_ms=123.45,
        tool_calls=None,
    )


@pytest.fixture
def mock_provider(mock_llm_response):
    """Create a mock LLM provider.

    Use this fixture in unit tests that need a mocked provider with generate method.
    """
    provider = AsyncMock()
    provider.name = "openai"
    provider.generate = AsyncMock(return_value=mock_llm_response)
    return provider


# Shared test assertion helpers


def assert_successful_response(response, expected_status=200):
    """Assert that a response is successful with expected status code.

    Args:
        response: HTTP response object
        expected_status: Expected HTTP status code (default: 200)
    """
    assert response.status_code == expected_status, (
        f"Expected status {expected_status}, got {response.status_code}. "
        f"Response: {response.text}"
    )


def assert_error_response(response, expected_status, expected_detail_substring=None):
    """Assert that a response is an error with expected status and detail.

    Args:
        response: HTTP response object
        expected_status: Expected HTTP error status code
        expected_detail_substring: Optional substring to check in error detail
    """
    assert response.status_code == expected_status, (
        f"Expected status {expected_status}, got {response.status_code}. "
        f"Response: {response.text}"
    )
    if expected_detail_substring:
        data = response.json()
        assert "detail" in data, "Expected 'detail' field in error response"
        assert expected_detail_substring in data["detail"], (
            f"Expected '{expected_detail_substring}' in error detail, "
            f"got: {data['detail']}"
        )


def assert_response_has_fields(response, *fields):
    """Assert that a JSON response contains expected fields.

    Args:
        response: HTTP response object
        *fields: Field names that should exist in response JSON
    """
    data = response.json()
    for field in fields:
        assert field in data, f"Expected field '{field}' in response, got keys: {list(data.keys())}"


def assert_llm_response_valid(response_data):
    """Assert that a chat/LLM response has valid structure.

    Args:
        response_data: Response data dictionary from LLM endpoint
    """
    assert "response" in response_data, "Expected 'response' field"
    assert "model" in response_data, "Expected 'model' field"
    assert "session_id" in response_data, "Expected 'session_id' field"
    assert "usage" in response_data, "Expected 'usage' field"

    usage = response_data["usage"]
    assert "prompt_tokens" in usage, "Expected 'prompt_tokens' in usage"
    assert "completion_tokens" in usage, "Expected 'completion_tokens' in usage"
    assert "total_tokens" in usage, "Expected 'total_tokens' in usage"
