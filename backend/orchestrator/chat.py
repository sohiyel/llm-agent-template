"""Chat orchestrator - coordinates LLM calls, memory, RAG, and tools."""

import logging
import uuid
from typing import TYPE_CHECKING

from langsmith import traceable

from backend.config.settings import get_settings
from backend.orchestrator.pipeline import ChatPipeline

if TYPE_CHECKING:
    from backend.api.schemas.chat import ChatResponse

logger = logging.getLogger(__name__)


@traceable(name="chat_request", run_type="chain")
async def process_chat_request(
    message: str,
    session_id: str | None = None,
    enable_rag: bool = False,
    enable_tools: bool = False,
    temperature: float | None = None,
    max_tokens: int | None = None,
    stream: bool = False,
) -> "ChatResponse":
    """Process a chat request through the orchestration pipeline.

    This function orchestrates:
    1. Memory context loading and windowing
    2. RAG retrieval (when enable_rag=True)
    3. LLM generation with optional tool calling
    4. Tool execution loop (when enable_tools=True)
    5. Memory persistence
    6. Response formatting with tracing

    Args:
        message: User's input message
        session_id: Optional session identifier for context
        enable_rag: Whether to use RAG retrieval
        enable_tools: Whether to enable tool usage
        temperature: LLM temperature override
        max_tokens: Maximum tokens for response
        stream: Whether to stream the response

    Returns:
        ChatResponse with generated content and metadata

    Raises:
        ProviderError: If LLM provider encounters an error
        ValueError: If required configuration is missing

    Note:
        Tool execution is only supported in non-streaming mode.
        If stream=True and enable_tools=True, tools will be disabled automatically.
    """
    settings = get_settings()

    # Generate session ID if not provided
    if not session_id:
        session_id = str(uuid.uuid4())

    # Initialize and run pipeline
    pipeline = ChatPipeline(settings)
    return await pipeline.process(
        message=message,
        session_id=session_id,
        enable_rag=enable_rag,
        enable_tools=enable_tools,
        temperature=temperature,
        max_tokens=max_tokens,
        stream=stream,
    )
