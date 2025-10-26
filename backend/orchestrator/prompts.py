"""Prompt templates for chat orchestration."""


class PromptTemplates:
    """Central repository for system prompts and message templates."""

    DEFAULT_SYSTEM_PROMPT = "You are a helpful AI assistant."

    @staticmethod
    def create_rag_system_message(context_text: str) -> str:
        """Create system message for RAG-enhanced responses.

        Args:
            context_text: Formatted context from RAG retrieval

        Returns:
            System message string with RAG context
        """
        return f"""You have access to the following relevant information from the knowledge base:

{context_text}

Use this information to answer the user's question accurately. If the information is relevant, cite your sources. If the knowledge base doesn't contain relevant information, say so and answer based on your general knowledge."""

    @staticmethod
    def format_conversation_for_provider(messages: list[dict]) -> str:
        """Format conversation history for simple string-based providers.

        Args:
            messages: List of message dictionaries with 'role' and 'content'

        Returns:
            Formatted conversation string
        """
        return "\n".join(
            [f"{msg['role']}: {msg.get('content', '')}" for msg in messages if msg.get("content")]
        )
