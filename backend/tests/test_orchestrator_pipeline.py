"""Tests for orchestrator pipeline components."""

from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from backend.orchestrator.context_builder import ContextBuilder, ConversationContext
from backend.orchestrator.prompts import PromptTemplates
from backend.orchestrator.tool_executor import ToolExecutor, ToolExecutionResult
from backend.providers.base import LLMResponse


@pytest.fixture
def mock_settings():
    """Create mock settings object."""
    settings = MagicMock()
    settings.rag_enabled = True
    settings.rag_top_k = 5
    settings.memory_max_tokens = 2000
    settings.memory_max_turns = 10
    settings.llm_model = "gpt-4"
    settings.tools_enabled = True
    settings.web_search_enabled = True
    settings.tools_max_iterations = 3
    return settings


class TestPromptTemplates:
    """Tests for PromptTemplates."""

    def test_create_rag_system_message(self):
        """Test RAG system message creation."""
        context = "Test context from knowledge base"
        message = PromptTemplates.create_rag_system_message(context)

        assert "Test context from knowledge base" in message
        assert "knowledge base" in message
        assert "cite your sources" in message.lower()

    def test_format_conversation_for_provider(self):
        """Test conversation formatting."""
        messages = [
            {"role": "user", "content": "Hello"},
            {"role": "assistant", "content": "Hi there"},
            {"role": "user", "content": "How are you?"},
        ]

        formatted = PromptTemplates.format_conversation_for_provider(messages)

        assert "user: Hello" in formatted
        assert "assistant: Hi there" in formatted
        assert "user: How are you?" in formatted

    def test_format_conversation_skips_empty_content(self):
        """Test that messages without content are skipped."""
        messages = [
            {"role": "user", "content": "Hello"},
            {"role": "assistant", "content": None},
            {"role": "user", "content": "Anyone there?"},
        ]

        formatted = PromptTemplates.format_conversation_for_provider(messages)

        assert "user: Hello" in formatted
        assert "user: Anyone there?" in formatted
        assert "assistant:" not in formatted


class TestContextBuilder:
    """Tests for ContextBuilder."""

    @pytest.mark.asyncio
    async def test_build_conversation_context_without_rag(self, mock_settings):
        """Test building context without RAG."""
        builder = ContextBuilder(mock_settings)
        history = [{"role": "user", "content": "Previous message"}]

        context = await builder.build_conversation_context(
            current_message="Current message",
            conversation_history=history,
            enable_rag=False,
        )

        assert isinstance(context, ConversationContext)
        assert len(context.messages) == 2  # history + current
        assert context.messages[-1]["content"] == "Current message"
        assert len(context.citations) == 0

    @pytest.mark.asyncio
    async def test_build_conversation_context_with_rag(self, mock_settings):
        """Test building context with RAG enabled."""
        builder = ContextBuilder(mock_settings)
        history = [{"role": "user", "content": "Previous message"}]

        # Mock RAG retrieval to return empty (no RAG setup in tests)
        with patch.object(builder, "_perform_rag_retrieval", return_value=[]):
            context = await builder.build_conversation_context(
                current_message="What is the weather?",
                conversation_history=history,
                enable_rag=True,
            )

        assert isinstance(context, ConversationContext)
        assert len(context.messages) >= 2

    def test_apply_conversation_window(self, mock_settings):
        """Test conversation window application."""
        from backend.memory.models import Message

        builder = ContextBuilder(mock_settings)

        # Create a short conversation with Message objects
        messages = [Message(session_id="test", role="user", content=f"Message {i}", model="gpt-4") for i in range(5)]

        windowed = builder.apply_conversation_window(messages, "gpt-4")

        # Should return a list of dicts with system prompt
        assert isinstance(windowed, list)
        assert len(windowed) > 0
        assert windowed[0]["role"] == "system"  # System prompt is added


class TestToolExecutor:
    """Tests for ToolExecutor."""

    @pytest.fixture
    def mock_provider(self):
        """Create mock LLM provider."""
        provider = MagicMock()
        provider.generate = AsyncMock()
        return provider

    @pytest.fixture
    def mock_registry(self):
        """Create mock tool registry."""
        registry = MagicMock()
        tool = MagicMock()
        tool.execute = AsyncMock()
        registry.get.return_value = tool
        return registry

    @pytest.mark.asyncio
    async def test_execute_tool_loop_no_tools(self, mock_settings, mock_provider):
        """Test tool loop when no tool calls are present."""
        executor = ToolExecutor(mock_settings)

        initial_response = LLMResponse(
            content="Direct answer",
            model="gpt-4",
            tool_calls=None,
        )

        result = await executor.execute_tool_loop(
            initial_response=initial_response,
            conversation_history=[],
            provider=mock_provider,
            provider_options=MagicMock(),
            tools=None,
            tool_choice=None,
        )

        assert isinstance(result, ToolExecutionResult)
        assert result.iterations == 0
        assert result.final_response.content == "Direct answer"
        assert len(result.tool_messages) == 0

    @pytest.mark.asyncio
    async def test_execute_tool_loop_with_tools(self, mock_settings, mock_provider, mock_registry):
        """Test tool loop with tool calls."""
        executor = ToolExecutor(mock_settings)

        # Initial response with tool call
        initial_response = LLMResponse(
            content="",
            model="gpt-4",
            tool_calls=[
                {
                    "id": "call_123",
                    "function": {"name": "web_search", "arguments": '{"query": "test"}'},
                }
            ],
        )

        # Mock tool execution
        tool = MagicMock()
        tool.input_schema = {"type": "object", "properties": {}}
        tool_result = MagicMock()
        tool_result.success = True
        tool_result.data = {"results": [{"title": "Result"}]}
        tool_result.metadata = {"formatted_markdown": "# Result"}
        tool.execute = AsyncMock(return_value=tool_result)
        mock_registry.get.return_value = tool

        # Mock follow-up LLM response (no more tool calls)
        mock_provider.generate.return_value = LLMResponse(
            content="Based on search results...",
            model="gpt-4",
            tool_calls=None,
        )

        with patch("backend.orchestrator.tool_executor.get_registry", return_value=mock_registry):
            result = await executor.execute_tool_loop(
                initial_response=initial_response,
                conversation_history=[],
                provider=mock_provider,
                provider_options=MagicMock(),
                tools=[{"type": "function", "function": {"name": "web_search"}}],
                tool_choice="auto",
            )

        assert result.iterations == 1
        assert len(result.tool_messages) == 1
        assert result.final_response.content == "Based on search results..."

    @pytest.mark.asyncio
    async def test_ensure_response_content_empty(self, mock_settings):
        """Test fallback when response content is empty."""
        executor = ToolExecutor(mock_settings)

        empty_response = LLMResponse(content="", model="gpt-4")

        result = executor._ensure_response_content(empty_response, iterations=0, consecutive_failures=0)

        assert result.content != ""
        assert "unable to provide a response" in result.content.lower()

    @pytest.mark.asyncio
    async def test_ensure_response_content_after_failures(self, mock_settings):
        """Test fallback message after consecutive failures."""
        executor = ToolExecutor(mock_settings)

        empty_response = LLMResponse(content="", model="gpt-4")

        result = executor._ensure_response_content(empty_response, iterations=2, consecutive_failures=3)

        assert "technical difficulties" in result.content.lower()


class TestToolExecutorErrorHandling:
    """Tests for ToolExecutor error handling."""

    @pytest.fixture
    def executor(self, mock_settings):
        return ToolExecutor(mock_settings)

    @pytest.fixture
    def mock_registry(self):
        registry = MagicMock()
        return registry

    @pytest.mark.asyncio
    async def test_execute_single_tool_invalid_json(self, executor, mock_registry):
        """Test handling of invalid JSON in tool arguments."""
        result_text, failed = await executor._execute_single_tool(
            tool_name="test_tool",
            tool_args_json="invalid json {",
            tool_call_id="call_123",
            registry=mock_registry,
        )

        assert failed is True
        assert "Failed to parse tool arguments" in result_text

    @pytest.mark.asyncio
    async def test_execute_single_tool_not_found(self, executor, mock_registry):
        """Test handling when tool is not found in registry."""
        mock_registry.get.return_value = None

        result_text, failed = await executor._execute_single_tool(
            tool_name="nonexistent_tool",
            tool_args_json='{"query": "test"}',
            tool_call_id="call_123",
            registry=mock_registry,
        )

        assert failed is True
        assert "not found in registry" in result_text
