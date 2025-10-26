"""Main orchestration pipeline for chat processing."""

import logging
import time
from typing import TYPE_CHECKING

from backend.memory import MemoryStore
from backend.orchestrator.context_builder import ContextBuilder
from backend.orchestrator.prompts import PromptTemplates
from backend.orchestrator.response_builder import ResponseBuilder
from backend.orchestrator.tool_executor import (
    TOOL_USE_PLACEHOLDER_MESSAGE,
    ToolExecutor,
)
from backend.providers.base import LLMProviderOptions
from backend.providers.factory import get_provider
from backend.tools import get_registry

if TYPE_CHECKING:
    from backend.api.schemas.chat import ChatResponse  # noqa: F401

logger = logging.getLogger(__name__)


class ChatPipeline:
    """Orchestrates the full chat processing pipeline."""

    def __init__(self, settings):
        """Initialize pipeline with settings.

        Args:
            settings: Application settings object
        """
        self.settings = settings
        self.context_builder = ContextBuilder(settings)
        self.tool_executor = ToolExecutor(settings)
        self.memory_store = MemoryStore()

    async def process(
        self,
        message: str,
        session_id: str,
        enable_rag: bool = False,
        enable_tools: bool = False,
        temperature: float | None = None,
        max_tokens: int | None = None,
        stream: bool = False,
    ) -> "ChatResponse":
        """Process a chat request through the pipeline.

        Args:
            message: User's input message
            session_id: Session identifier
            enable_rag: Whether to use RAG retrieval
            enable_tools: Whether to enable tool usage
            temperature: LLM temperature override
            max_tokens: Maximum tokens for response
            stream: Whether to stream the response

        Returns:
            ChatResponse with generated content and metadata
        """
        # Import at runtime to avoid circular import
        from backend.api.schemas.chat import ChatResponse  # noqa: F401

        start_time = time.perf_counter()

        logger.info(
            "Processing chat request: session_id=%s, rag=%s, tools=%s",
            session_id,
            enable_rag,
            enable_tools,
        )

        # Step 1: Load conversation history
        conversation_history = await self._load_conversation_history(session_id)

        # Step 2: Build context with RAG if enabled
        context = await self.context_builder.build_conversation_context(
            current_message=message,
            conversation_history=conversation_history,
            enable_rag=enable_rag,
        )

        # Step 3: Prepare tools if enabled
        tools, tool_choice = self._prepare_tools(enable_tools, stream)

        # Step 4: Call LLM
        llm_start_time = time.perf_counter()
        provider_options = self._build_provider_options(
            temperature=temperature,
            max_tokens=max_tokens,
            stream=stream,
            tools=tools,
            tool_choice=tool_choice,
        )

        provider = self._get_provider()
        llm_response = await self._call_llm(provider, context.messages, provider_options)
        llm_latency_ms = (time.perf_counter() - llm_start_time) * 1000

        # Step 5: Execute tool loop if needed
        tool_messages = []
        if llm_response.tool_calls and tools and not stream:
            result = await self.tool_executor.execute_tool_loop(
                initial_response=llm_response,
                conversation_history=context.messages,
                provider=provider,
                provider_options=provider_options,
                tools=tools,
                tool_choice=tool_choice,
            )
            llm_response = result.final_response
            tool_messages = result.tool_messages
            llm_latency_ms = (time.perf_counter() - llm_start_time) * 1000

        # Step 6: Persist to memory
        await self._persist_to_memory(
            session_id=session_id,
            user_message=message,
            assistant_response=llm_response,
            tool_messages=tool_messages,
        )

        # Step 7: Build response
        total_latency_ms = (time.perf_counter() - start_time) * 1000
        logger.debug(
            "LLM latency: %.2fms, Total latency: %.2fms",
            llm_latency_ms,
            total_latency_ms,
        )

        return ResponseBuilder.build_response(
            llm_response=llm_response,
            session_id=session_id,
            citations=context.citations,
            llm_latency_ms=llm_latency_ms,
            enable_rag=enable_rag,
            enable_tools=enable_tools,
        )

    async def _load_conversation_history(self, session_id: str) -> list[dict]:
        """Load and window conversation history.

        Args:
            session_id: Session identifier

        Returns:
            Windowed conversation history
        """
        logger.debug("Reading conversation history for session: %s", session_id)
        await self.memory_store.get_or_create_session(session_id)
        messages = await self.memory_store.get_messages(session_id)

        # Apply conversation window
        conversation_history = self.context_builder.apply_conversation_window(
            messages=messages,
            model=self.settings.llm_model,
        )

        return conversation_history

    def _prepare_tools(self, enable_tools: bool, stream: bool) -> tuple[list[dict] | None, str | None]:
        """Prepare tool definitions if enabled.

        Args:
            enable_tools: Whether tools are requested
            stream: Whether streaming is enabled

        Returns:
            Tuple of (tools, tool_choice)
        """
        # Streaming not supported with tools
        if stream and enable_tools:
            logger.warning(
                "Tool execution is not supported in streaming mode. "
                "Tools have been disabled for this request."
            )
            return None, None

        if not enable_tools or not self.settings.tools_enabled or not self.settings.web_search_enabled:
            return None, None

        try:
            registry = get_registry()
            tools = registry.to_openai_functions()

            if tools:
                logger.debug("Prepared %d tools for LLM", len(tools))
                return tools, "auto"

        except Exception as e:
            logger.error("Tool preparation failed: %s", str(e))

        return None, None

    def _build_provider_options(
        self,
        temperature: float | None,
        max_tokens: int | None,
        stream: bool,
        tools: list[dict] | None,
        tool_choice: str | None,
    ) -> LLMProviderOptions:
        """Build provider options from settings and overrides.

        Args:
            temperature: Temperature override
            max_tokens: Max tokens override
            stream: Whether to stream
            tools: Tool definitions
            tool_choice: Tool choice setting

        Returns:
            LLMProviderOptions instance
        """
        return LLMProviderOptions(
            model=self.settings.llm_model,
            temperature=temperature if temperature is not None else self.settings.llm_temperature,
            max_tokens=max_tokens if max_tokens is not None else self.settings.llm_max_tokens,
            timeout=self.settings.llm_timeout,
            stream=stream,
            tools=tools,
            tool_choice=tool_choice,
        )

    def _get_provider(self):
        """Get LLM provider instance.

        Returns:
            Configured LLM provider

        Raises:
            ValueError: If API key not configured
        """
        api_key = self.settings.openai_api_key.get_secret_value() if self.settings.openai_api_key else None
        if not api_key:
            logger.error("LLM provider API key not configured")
            raise ValueError("LLM provider API key not configured. Please check environment variables.")

        provider_config = {
            "api_key": api_key,
            "model": self.settings.llm_model,
            "temperature": self.settings.llm_temperature,
            "timeout": self.settings.llm_timeout,
            "max_retries": self.settings.llm_max_retries,
        }

        provider = get_provider(self.settings.llm_provider, provider_config)
        logger.debug("Using provider: %s with model: %s", provider.name, self.settings.llm_model)
        return provider

    async def _call_llm(self, provider, messages: list[dict], options: LLMProviderOptions):
        """Call LLM provider with messages.

        Args:
            provider: LLM provider instance
            messages: Conversation messages
            options: Provider options

        Returns:
            LLM response
        """
        # Convert messages to string format for providers that need it
        if isinstance(messages, list):
            prompt_str = PromptTemplates.format_conversation_for_provider(messages)
            return await provider.generate(prompt_str, options)
        else:
            return await provider.generate(messages, options)

    async def _persist_to_memory(
        self,
        session_id: str,
        user_message: str,
        assistant_response,
        tool_messages: list[dict],
    ):
        """Persist conversation to memory store.

        Args:
            session_id: Session identifier
            user_message: User's message
            assistant_response: LLM response
            tool_messages: Tool execution messages
        """
        logger.debug("Writing messages to memory for session: %s", session_id)

        # Store user message
        await self.memory_store.add_message(
            session_id=session_id,
            role="user",
            content=user_message,
            model=self.settings.llm_model,
        )

        # Store tool call results if any
        if tool_messages:
            logger.debug("Storing %d tool call results to memory", len(tool_messages))

            # Store placeholder for assistant tool use
            await self.memory_store.add_message(
                session_id=session_id,
                role="assistant",
                content=TOOL_USE_PLACEHOLDER_MESSAGE,
                model=assistant_response.model,
            )

            # Store each tool result
            for tool_msg in tool_messages:
                await self.memory_store.add_message(
                    session_id=session_id,
                    role="tool",
                    content=tool_msg["content"],
                    model=self.settings.llm_model,
                )

        # Store assistant response
        await self.memory_store.add_message(
            session_id=session_id,
            role="assistant",
            content=assistant_response.content,
            model=assistant_response.model,
            finish_reason=assistant_response.finish_reason,
            token_count=assistant_response.usage.completion_tokens if assistant_response.usage else None,
        )
