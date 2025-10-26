"""Context building for RAG and conversation assembly."""

import logging
from dataclasses import dataclass
from typing import TYPE_CHECKING

from langsmith import traceable
from langsmith.run_helpers import get_current_run_tree

from backend.memory import ConversationWindow
from backend.orchestrator.prompts import PromptTemplates
from backend.rag import get_rag_factory

if TYPE_CHECKING:
    from backend.api.schemas.chat import Citation  # noqa: F401

logger = logging.getLogger(__name__)


@dataclass
class ConversationContext:
    """Assembled context for LLM generation."""

    messages: list[dict]
    citations: list


class ContextBuilder:
    """Builds conversation context with RAG and memory."""

    def __init__(self, settings):
        """Initialize context builder with settings.

        Args:
            settings: Application settings object
        """
        self.settings = settings

    async def build_conversation_context(
        self,
        current_message: str,
        conversation_history: list[dict],
        enable_rag: bool = False,
    ) -> ConversationContext:
        """Build complete conversation context with RAG if enabled.

        Args:
            current_message: Current user message
            conversation_history: Previous conversation turns
            enable_rag: Whether to perform RAG retrieval

        Returns:
            ConversationContext with messages and citations
        """
        citations = []
        messages = conversation_history.copy()

        # Add current user message
        messages.append({"role": "user", "content": current_message})

        # Perform RAG retrieval if enabled
        if enable_rag and self.settings.rag_enabled:
            logger.debug("Performing RAG retrieval for query")
            contexts = await self._perform_rag_retrieval(current_message)

            if contexts:
                logger.debug("Retrieved %d contexts from RAG", len(contexts))

                # Format contexts and inject into conversation
                context_text, citations = self._format_and_inject_rag(contexts, messages)

        return ConversationContext(messages=messages, citations=citations)

    @traceable(name="rag_retrieval", run_type="retriever")
    async def _perform_rag_retrieval(self, query: str) -> list[dict]:
        """Perform RAG retrieval with tracing.

        Args:
            query: User query for retrieval

        Returns:
            List of retrieved contexts or empty list on error
        """
        try:
            # Initialize RAG components using factory
            factory = get_rag_factory()
            retriever = factory.create_retriever()

            # Retrieve relevant contexts
            contexts = await retriever.retrieve(query=query, use_mmr=True)

            # Add metadata to trace
            run_tree = get_current_run_tree()
            if run_tree:
                run_tree.extra = {
                    **(run_tree.extra or {}),
                    "top_k": self.settings.rag_top_k,
                    "use_mmr": True,
                    "num_results": len(contexts),
                    "query_length": len(query),
                }

            return contexts

        except ValueError as e:
            logger.warning("RAG retrieval failed due to configuration: %s", str(e))
            return []
        except Exception as e:
            logger.error("RAG retrieval failed unexpectedly: %s", str(e), exc_info=True)
            return []

    def _format_and_inject_rag(
        self,
        contexts: list[dict],
        messages: list[dict],
    ) -> tuple[str, list]:
        """Format RAG contexts and inject into conversation.

        Args:
            contexts: Retrieved context documents
            messages: Conversation messages list (modified in place)

        Returns:
            Tuple of (formatted_context_text, citations)
        """
        citations = []

        try:
            # Import at runtime to avoid circular import
            from backend.api.schemas.chat import Citation

            factory = get_rag_factory()
            retriever = factory.create_retriever()

            # Format contexts for prompt
            context_text = retriever.format_contexts_for_prompt(contexts, include_citations=True)

            # Create RAG system message
            rag_system_msg = PromptTemplates.create_rag_system_message(context_text)

            # Inject before last message (user's current message)
            messages.insert(-1, {"role": "system", "content": rag_system_msg})

            # Collect citations
            citations = [
                Citation(
                    document_id=ctx["document_id"],
                    title=ctx["title"],
                    uri=ctx["uri"],
                )
                for ctx in retriever.get_unique_sources(contexts)
            ]

            return context_text, citations

        except ValueError as e:
            logger.warning("Failed to initialize RAG components for formatting: %s", str(e))
            return "", []

    def apply_conversation_window(
        self,
        messages: list[dict],
        model: str,
    ) -> list[dict]:
        """Apply conversation window to limit context size.

        Args:
            messages: Full conversation history
            model: Model name for token counting

        Returns:
            Windowed conversation history
        """
        window = ConversationWindow(
            max_tokens=self.settings.memory_max_tokens,
            max_turns=self.settings.memory_max_turns,
            model=model,
            system_prompt=PromptTemplates.DEFAULT_SYSTEM_PROMPT,
        )
        windowed = window.apply_window(messages)
        logger.debug("Conversation window: %d messages in context", len(windowed))
        return windowed
