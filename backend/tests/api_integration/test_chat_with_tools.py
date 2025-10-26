"""Integration tests for chat with tools (web search) enabled."""

import pytest
from httpx import AsyncClient


@pytest.mark.asyncio
async def test_chat_with_tools_current_events(client: AsyncClient):
    """Test chat with tools for current events question."""
    response = await client.post(
        "/chat",
        json={
            "message": "What are the latest developments in AI in 2025?",
            "session_id": "test-tools-events",
            "enable_tools": True,
            "enable_rag": False,
        },
    )

    assert response.status_code == 200
    data = response.json()
    assert "message" in data
    assert len(data["message"]) > 0
    # When tools are used, the response should be more detailed
    assert len(data["message"]) > 50


@pytest.mark.asyncio
async def test_chat_with_tools_specific_query(client: AsyncClient):
    """Test chat with tools for specific information query."""
    response = await client.post(
        "/chat",
        json={
            "message": "What is the latest version of Python?",
            "session_id": "test-tools-python",
            "enable_tools": True,
            "enable_rag": False,
        },
    )

    assert response.status_code == 200
    data = response.json()
    assert "message" in data
    # Response should mention a Python version
    message_lower = data["message"].lower()
    assert "python" in message_lower
    assert "version" in message_lower or "3." in message_lower


@pytest.mark.asyncio
async def test_chat_without_tools(client: AsyncClient):
    """Test chat with tools explicitly disabled."""
    response = await client.post(
        "/chat",
        json={
            "message": "What happened in the news today?",
            "session_id": "test-no-tools",
            "enable_tools": False,
            "enable_rag": False,
        },
    )

    assert response.status_code == 200
    data = response.json()
    assert "message" in data
    # Without tools, model should indicate it doesn't have current information
    message_lower = data["message"].lower()
    assert (
        "don't have access" in message_lower
        or "don't have live access" in message_lower
        or "cannot access" in message_lower
        or "can't access" in message_lower
        or "can't fetch" in message_lower
        or "can't browse" in message_lower
        or "cannot browse" in message_lower
        or "knowledge cutoff" in message_lower
        or "training data" in message_lower
        or "live access" in message_lower
        or "real-time" in message_lower
        or "current news" in message_lower
    )


@pytest.mark.asyncio
async def test_chat_multiturn_with_tools(client: AsyncClient):
    """Test multi-turn conversation with tools enabled."""
    session_id = "test-multiturn-tools"

    # First question - establish context
    response1 = await client.post(
        "/chat",
        json={
            "message": "What is TypeScript?",
            "session_id": session_id,
            "enable_tools": True,
        },
    )

    assert response1.status_code == 200
    data1 = response1.json()
    assert "typescript" in data1["message"].lower()

    # Follow-up question - should use session memory
    response2 = await client.post(
        "/chat",
        json={
            "message": "What are its main advantages over JavaScript?",
            "session_id": session_id,
            "enable_tools": True,
        },
    )

    assert response2.status_code == 200
    data2 = response2.json()
    # Response should understand "its" refers to TypeScript from context
    message_lower = data2["message"].lower()
    assert "typescript" in message_lower or "type" in message_lower
