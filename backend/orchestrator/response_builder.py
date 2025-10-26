"""Response formatting and metadata assembly."""

import logging
from typing import TYPE_CHECKING

from langsmith.run_helpers import get_current_run_tree

from backend.observability import TracerClient, create_usage_metadata
from backend.providers.base import LLMResponse

if TYPE_CHECKING:
    from backend.api.schemas.chat import ChatResponse, TokenUsage  # noqa: F401

logger = logging.getLogger(__name__)


class ResponseBuilder:
    """Builds ChatResponse with tracing metadata."""

    @staticmethod
    def build_response(
        llm_response: LLMResponse,
        session_id: str,
        citations: list | None,
        llm_latency_ms: float,
        enable_rag: bool = False,
        enable_tools: bool = False,
    ) -> "ChatResponse":
        """Build complete ChatResponse with metadata.

        Args:
            llm_response: Response from LLM provider
            session_id: Session identifier
            citations: RAG citations if any
            llm_latency_ms: LLM call latency in milliseconds
            enable_rag: Whether RAG was enabled
            enable_tools: Whether tools were enabled

        Returns:
            ChatResponse ready to return to client
        """
        # Import at runtime to avoid circular import
        from backend.api.schemas.chat import ChatResponse, TokenUsage

        # Build token usage
        usage = None
        if llm_response.usage:
            usage = TokenUsage(
                prompt_tokens=llm_response.usage.prompt_tokens,
                completion_tokens=llm_response.usage.completion_tokens,
                total_tokens=llm_response.usage.total_tokens,
            )

        # Generate trace URL
        trace_url = ResponseBuilder._generate_trace_url(
            llm_response, llm_latency_ms, enable_rag, enable_tools
        )

        logger.info(
            "Chat request completed: llm_latency=%.2fms, tokens=%s, trace_url=%s",
            llm_latency_ms,
            usage.total_tokens if usage else "unknown",
            trace_url or "none",
        )

        return ChatResponse(
            message=llm_response.content,
            session_id=session_id,
            model=llm_response.model,
            finish_reason=llm_response.finish_reason,
            usage=usage,
            latency_ms=llm_latency_ms,
            provider=llm_response.provider,
            citations=citations if citations else None,
            trace_url=trace_url,
        )

    @staticmethod
    def _generate_trace_url(
        llm_response: LLMResponse,
        llm_latency_ms: float,
        enable_rag: bool,
        enable_tools: bool,
    ) -> str | None:
        """Generate LangSmith trace URL and add metadata.

        Args:
            llm_response: LLM response with usage stats
            llm_latency_ms: Latency in milliseconds
            enable_rag: Whether RAG was enabled
            enable_tools: Whether tools were enabled

        Returns:
            Trace URL string or None if tracing disabled
        """
        trace_url = None

        if TracerClient.is_enabled():
            try:
                # Get current run tree to extract run ID
                run_tree = get_current_run_tree()
                if run_tree and run_tree.id:
                    trace_url = TracerClient.create_trace_url(str(run_tree.id))

                # Add metadata to the current trace
                if run_tree:
                    # Add usage and cost metadata
                    if llm_response.usage:
                        metadata = create_usage_metadata(
                            prompt_tokens=llm_response.usage.prompt_tokens,
                            completion_tokens=llm_response.usage.completion_tokens,
                            total_tokens=llm_response.usage.total_tokens,
                            model=llm_response.model,
                            provider=llm_response.provider or "openai",
                            latency_ms=llm_latency_ms,
                        )
                        run_tree.extra = {**(run_tree.extra or {}), **metadata}

                    # Add flags and configuration
                    run_tree.tags = run_tree.tags or []
                    if enable_rag:
                        run_tree.tags.append("rag_enabled")
                    if enable_tools:
                        run_tree.tags.append("tools_enabled")
                    run_tree.tags.append(f"model:{llm_response.model}")
                    run_tree.tags.append(f"provider:{llm_response.provider or 'openai'}")

            except Exception as e:
                logger.warning("Failed to attach trace metadata: %s", str(e))

        return trace_url
