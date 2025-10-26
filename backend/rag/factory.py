"""Factory for creating and caching RAG components."""

import logging
from functools import lru_cache

from backend.config.settings import Settings, get_settings
from backend.rag.embeddings import OpenAIEmbeddingProvider
from backend.rag.ingestion import DocumentIngestionPipeline
from backend.rag.retrieval import RAGRetriever
from backend.rag.splitter import TokenAwareTextSplitter
from backend.rag.store import VectorStore

logger = logging.getLogger(__name__)


class RAGFactory:
    """Factory for creating RAG components with consistent configuration."""

    def __init__(self, settings: Settings | None = None):
        """Initialize RAG factory.

        Args:
            settings: Application settings (defaults to global settings)
        """
        self.settings = settings or get_settings()

    def create_embedding_provider(self) -> OpenAIEmbeddingProvider:
        """Create configured embedding provider.

        Returns:
            OpenAIEmbeddingProvider instance

        Raises:
            ValueError: If OpenAI API key not configured
        """
        api_key = self.settings.openai_api_key.get_secret_value() if self.settings.openai_api_key else None
        if not api_key:
            raise ValueError("OpenAI API key not configured")

        return OpenAIEmbeddingProvider(
            api_key=api_key,
            model=self.settings.rag_embedding_model,
            timeout=self.settings.llm_timeout,
            max_retries=self.settings.llm_max_retries,
        )

    def create_vector_store(self) -> VectorStore:
        """Create vector store instance.

        Returns:
            VectorStore instance
        """
        return VectorStore()

    def create_text_splitter(self) -> TokenAwareTextSplitter:
        """Create configured text splitter.

        Returns:
            TokenAwareTextSplitter instance
        """
        return TokenAwareTextSplitter(
            chunk_size=self.settings.rag_chunk_size,
            chunk_overlap=self.settings.rag_chunk_overlap,
            model=self.settings.llm_model,
        )

    def create_retriever(self) -> RAGRetriever:
        """Create configured RAG retriever.

        Returns:
            RAGRetriever instance

        Raises:
            ValueError: If OpenAI API key not configured
        """
        return RAGRetriever(
            embedding_provider=self.create_embedding_provider(),
            vector_store=self.create_vector_store(),
            top_k=self.settings.rag_top_k,
            mmr_diversity=self.settings.rag_mmr_diversity,
            min_similarity=self.settings.rag_min_similarity,
        )

    def create_ingestion_pipeline(self) -> DocumentIngestionPipeline:
        """Create configured ingestion pipeline.

        Returns:
            DocumentIngestionPipeline instance

        Raises:
            ValueError: If OpenAI API key not configured
        """
        return DocumentIngestionPipeline(
            embedding_provider=self.create_embedding_provider(),
            vector_store=self.create_vector_store(),
            text_splitter=self.create_text_splitter(),
        )


@lru_cache(maxsize=1)
def get_rag_factory(settings: Settings | None = None) -> RAGFactory:
    """Get singleton RAG factory instance.

    Args:
        settings: Optional settings override

    Returns:
        Cached RAGFactory instance
    """
    return RAGFactory(settings or get_settings())
