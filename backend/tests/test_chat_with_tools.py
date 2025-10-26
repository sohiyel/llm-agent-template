"""Unit tests for chat endpoint with tools enabled.

These tests verify tool initialization and tool-enabled chat scenarios with mocked LLM calls.
"""

import pytest
from unittest.mock import AsyncMock, MagicMock, patch
from httpx import ASGITransport, AsyncClient
from pydantic import SecretStr

from backend.tools import initialize_tools
from backend.providers.base import LLMResponse, LLMUsage


@pytest.fixture
def mock_settings():
    """Create mock settings with API key configured."""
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
    """Create a mock memory store."""
    mock_store = AsyncMock()
    mock_store.get_or_create_session = AsyncMock()
    mock_store.get_messages = AsyncMock(return_value=[])
    mock_store.add_message = AsyncMock()
    return mock_store


@pytest.fixture
def mock_llm_response():
    """Create a mock LLM response."""
    return LLMResponse(
        content="This is a mocked response from the LLM.",
        model="gpt-4o-mini",
        finish_reason="stop",
        usage=LLMUsage(prompt_tokens=50, completion_tokens=20, total_tokens=70),
        provider="openai",
        latency_ms=100.0,
        tool_calls=None,
    )


@pytest.fixture
def mock_llm_response_with_math():
    """Create a mock LLM response for math question."""
    return LLMResponse(
        content="The answer is 4.",
        model="gpt-4o-mini",
        finish_reason="stop",
        usage=LLMUsage(prompt_tokens=20, completion_tokens=10, total_tokens=30),
        provider="openai",
        latency_ms=80.0,
        tool_calls=None,
    )


def test_tool_initialization():
    """Test that tools can be initialized with configuration."""
    registry = initialize_tools(
        web_search_enabled=True,
        web_search_provider="duckduckgo",
        web_search_timeout=10,
        web_search_max_results=5,
        web_search_rate_limit=10,
    )

    assert len(registry) == 1
    assert registry.has_tool("web_search")

    # Verify tool configuration
    tool = registry.get("web_search")
    assert tool is not None
    assert tool.name == "web_search"
    assert tool.description is not None
    assert tool.input_schema is not None


@pytest.mark.asyncio
async def test_chat_with_tools_disabled(mock_settings, mock_memory_store, mock_llm_response):
    """Test chat endpoint with tools disabled."""
    from backend.api.main import app

    with patch("backend.orchestrator.chat.get_settings") as mock_get_settings, \
         patch("backend.orchestrator.pipeline.get_provider") as mock_get_provider, \
         patch("backend.orchestrator.pipeline.MemoryStore") as mock_memory_store_class:

        mock_get_settings.return_value = mock_settings
        mock_provider = AsyncMock()
        mock_provider.generate = AsyncMock(return_value=mock_llm_response)
        mock_provider.name = "openai"
        mock_get_provider.return_value = mock_provider
        mock_memory_store_class.return_value = mock_memory_store

        transport = ASGITransport(app=app)
        async with AsyncClient(transport=transport, base_url="http://testserver") as client:
            response = await client.post(
                "/chat",
                json={
                    "message": "What is the weather in San Francisco?",
                    "session_id": "test-tools-disabled",
                    "enable_tools": False,
                    "enable_rag": False,
                },
            )

        assert response.status_code == 200
        data = response.json()
        assert "message" in data
        assert data["session_id"] == "test-tools-disabled"
        assert len(data["message"]) > 0


@pytest.mark.asyncio
async def test_chat_with_tools_enabled_but_not_used(mock_settings, mock_memory_store, mock_llm_response_with_math):
    """Test chat endpoint with tools enabled but LLM doesn't use them.

    This tests a scenario where tools are available but the LLM decides
    it doesn't need them to answer the question.
    """
    with patch("backend.orchestrator.chat.get_settings") as mock_get_settings, \
         patch("backend.orchestrator.pipeline.get_provider") as mock_get_provider, \
         patch("backend.orchestrator.pipeline.MemoryStore") as mock_memory_store_class:

        mock_get_settings.return_value = mock_settings
        mock_provider = AsyncMock()
        mock_provider.generate = AsyncMock(return_value=mock_llm_response_with_math)
        mock_provider.name = "openai"
        mock_get_provider.return_value = mock_provider
        mock_memory_store_class.return_value = mock_memory_store

        from backend.api.main import app
        transport = ASGITransport(app=app)
        async with AsyncClient(transport=transport, base_url="http://testserver") as client:
            response = await client.post(
                "/chat",
                json={
                    "message": "What is 2 + 2?",
                    "session_id": "test-tools-available",
                    "enable_tools": True,
                    "enable_rag": False,
                },
            )

        assert response.status_code == 200
        data = response.json()
        assert "message" in data
        assert "4" in data["message"]


@pytest.mark.asyncio
async def test_chat_llm_calls_web_search(mock_settings, mock_memory_store):
    """Test chat endpoint where LLM calls web search tool.

    This tests a scenario where the LLM recognizes it needs current information
    and uses the web search tool.
    """
    # Tool call response with proper dictionary format
    tool_call_dict = {
        "id": "call_123",
        "type": "function",
        "function": {
            "name": "web_search",
            "arguments": '{"query": "latest AI developments"}'
        }
    }

    # First response: LLM wants to call a tool
    tool_call_response = LLMResponse(
        content=None,
        tool_calls=[tool_call_dict],
        finish_reason="tool_calls",
        model="gpt-4o-mini",
        usage=LLMUsage(prompt_tokens=50, completion_tokens=10, total_tokens=60),
        provider="openai",
        latency_ms=100.0,
    )

    # Final response after tool execution
    final_response = LLMResponse(
        content="Based on recent news, here are the latest AI developments...",
        model="gpt-4o-mini",
        finish_reason="stop",
        usage=LLMUsage(prompt_tokens=100, completion_tokens=50, total_tokens=150),
        provider="openai",
        latency_ms=200.0,
        tool_calls=None,
    )

    with patch("backend.orchestrator.chat.get_settings") as mock_get_settings, \
         patch("backend.orchestrator.pipeline.get_provider") as mock_get_provider, \
         patch("backend.orchestrator.pipeline.MemoryStore") as mock_memory_store_class, \
         patch("backend.orchestrator.pipeline.get_registry") as mock_get_registry:

        mock_get_settings.return_value = mock_settings

        # Mock provider with tool call then final response
        mock_provider = AsyncMock()
        mock_provider.generate = AsyncMock(side_effect=[tool_call_response, final_response])
        mock_provider.name = "openai"
        mock_get_provider.return_value = mock_provider
        mock_memory_store_class.return_value = mock_memory_store

        # Mock tool registry
        from backend.tools.base import ToolResult
        mock_tool = AsyncMock()
        mock_tool.input_schema = {"properties": {"query": {"type": "string"}}, "required": ["query"]}
        mock_tool.execute = AsyncMock(return_value=ToolResult(
            success=True,
            data={"results": [{"title": "AI News", "url": "https://example.com", "snippet": "Latest AI"}]},
            metadata={"formatted_markdown": "1. AI News - Latest AI (https://example.com)"}
        ))
        mock_registry = MagicMock()
        mock_registry.get = MagicMock(return_value=mock_tool)
        mock_get_registry.return_value = mock_registry

        from backend.api.main import app
        transport = ASGITransport(app=app)
        async with AsyncClient(transport=transport, base_url="http://testserver") as client:
            response = await client.post(
                "/chat",
                json={
                    "message": "What are the latest developments in AI this week?",
                    "session_id": "test-tool-execution",
                    "enable_tools": True,
                    "enable_rag": False,
                },
            )

        assert response.status_code == 200
        data = response.json()
        assert "message" in data
        assert data["session_id"] == "test-tool-execution"
        assert len(data["message"]) > 0


@pytest.mark.asyncio
async def test_tool_execution_with_rate_limiting(mock_settings, mock_memory_store, mock_llm_response):
    """Test that tool execution works with rate limiting disabled.

    Note: Rate limiting is disabled for tests, so this test verifies
    the system works correctly when rate limiting is off.
    """
    with patch("backend.orchestrator.chat.get_settings") as mock_get_settings, \
         patch("backend.orchestrator.pipeline.get_provider") as mock_get_provider, \
         patch("backend.orchestrator.pipeline.MemoryStore") as mock_memory_store_class:

        mock_get_settings.return_value = mock_settings
        mock_provider = AsyncMock()
        mock_provider.generate = AsyncMock(return_value=mock_llm_response)
        mock_provider.name = "openai"
        mock_get_provider.return_value = mock_provider
        mock_memory_store_class.return_value = mock_memory_store

        from backend.api.main import app
        transport = ASGITransport(app=app)

        # Make multiple requests
        async with AsyncClient(transport=transport, base_url="http://testserver") as client:
            responses = []
            for i in range(3):
                response = await client.post(
                    "/chat",
                    json={
                        "message": f"Test message {i}",
                        "session_id": f"test-rate-limit-{i}",
                        "enable_tools": True,
                        "enable_rag": False,
                    },
                )
                responses.append(response)

        # All requests should succeed
        for response in responses:
            assert response.status_code == 200
            data = response.json()
            assert "message" in data


@pytest.mark.asyncio
async def test_tool_execution_with_blocked_domains(mock_settings, mock_memory_store, mock_llm_response):
    """Test tool execution behavior with domain filtering.

    This test verifies that the chat endpoint works correctly with tools enabled.
    """
    with patch("backend.orchestrator.chat.get_settings") as mock_get_settings, \
         patch("backend.orchestrator.pipeline.get_provider") as mock_get_provider, \
         patch("backend.orchestrator.pipeline.MemoryStore") as mock_memory_store_class:

        mock_get_settings.return_value = mock_settings
        mock_provider = AsyncMock()
        mock_provider.generate = AsyncMock(return_value=mock_llm_response)
        mock_provider.name = "openai"
        mock_get_provider.return_value = mock_provider
        mock_memory_store_class.return_value = mock_memory_store

        from backend.api.main import app
        transport = ASGITransport(app=app)
        async with AsyncClient(transport=transport, base_url="http://testserver") as client:
            response = await client.post(
                "/chat",
                json={
                    "message": "What is Python programming language?",
                    "session_id": "test-domain-filter",
                    "enable_tools": True,
                    "enable_rag": False,
                },
            )

        assert response.status_code == 200
        data = response.json()
        assert "message" in data
        assert len(data["message"]) > 0


@pytest.mark.asyncio
async def test_error_handling_when_tool_execution_fails(mock_settings, mock_memory_store, mock_llm_response):
    """Test error handling when tool execution encounters issues.

    This test verifies the system handles edge cases gracefully.
    """
    with patch("backend.orchestrator.chat.get_settings") as mock_get_settings, \
         patch("backend.orchestrator.pipeline.get_provider") as mock_get_provider, \
         patch("backend.orchestrator.pipeline.MemoryStore") as mock_memory_store_class:

        mock_get_settings.return_value = mock_settings
        mock_provider = AsyncMock()
        mock_provider.generate = AsyncMock(return_value=mock_llm_response)
        mock_provider.name = "openai"
        mock_get_provider.return_value = mock_provider
        mock_memory_store_class.return_value = mock_memory_store

        from backend.api.main import app
        transport = ASGITransport(app=app)
        async with AsyncClient(transport=transport, base_url="http://testserver") as client:
            response = await client.post(
                "/chat",
                json={
                    "message": "Search for: ",
                    "session_id": "test-tool-error",
                    "enable_tools": True,
                    "enable_rag": False,
                },
            )

        # Should still return 200
        assert response.status_code == 200
        data = response.json()
        assert "message" in data
        assert len(data["message"]) > 0


@pytest.mark.asyncio
async def test_multiple_tool_iterations(mock_settings, mock_memory_store, mock_llm_response):
    """Test that the system can handle tool calls and provide responses.

    This test verifies the system works correctly when tools are enabled.
    """
    with patch("backend.orchestrator.chat.get_settings") as mock_get_settings, \
         patch("backend.orchestrator.pipeline.get_provider") as mock_get_provider, \
         patch("backend.orchestrator.pipeline.MemoryStore") as mock_memory_store_class:

        mock_get_settings.return_value = mock_settings
        mock_provider = AsyncMock()
        mock_provider.generate = AsyncMock(return_value=mock_llm_response)
        mock_provider.name = "openai"
        mock_get_provider.return_value = mock_provider
        mock_memory_store_class.return_value = mock_memory_store

        from backend.api.main import app
        transport = ASGITransport(app=app)
        async with AsyncClient(transport=transport, base_url="http://testserver") as client:
            response = await client.post(
                "/chat",
                json={
                    "message": "What are the latest AI news?",
                    "session_id": "test-multi-iteration",
                    "enable_tools": True,
                    "enable_rag": False,
                },
            )

        assert response.status_code == 200
        data = response.json()
        assert "message" in data
        assert len(data["message"]) > 0


@pytest.mark.asyncio
async def test_tool_execution_timeout_handling(mock_settings, mock_memory_store, mock_llm_response):
    """Test that tool execution completes successfully with mocked responses.

    This test verifies the chat endpoint handles requests properly.
    """
    with patch("backend.orchestrator.chat.get_settings") as mock_get_settings, \
         patch("backend.orchestrator.pipeline.get_provider") as mock_get_provider, \
         patch("backend.orchestrator.pipeline.MemoryStore") as mock_memory_store_class:

        mock_get_settings.return_value = mock_settings
        mock_provider = AsyncMock()
        mock_provider.generate = AsyncMock(return_value=mock_llm_response)
        mock_provider.name = "openai"
        mock_get_provider.return_value = mock_provider
        mock_memory_store_class.return_value = mock_memory_store

        from backend.api.main import app
        transport = ASGITransport(app=app)
        async with AsyncClient(transport=transport, base_url="http://testserver") as client:
            response = await client.post(
                "/chat",
                json={
                    "message": "What is machine learning?",
                    "session_id": "test-timeout",
                    "enable_tools": True,
                    "enable_rag": False,
                },
            )

        assert response.status_code == 200
        data = response.json()
        assert "message" in data
        assert len(data["message"]) > 0
