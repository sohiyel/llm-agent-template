"""Tests for RAG factory."""

import pytest

from backend.config.settings import Settings
from backend.rag.embeddings import OpenAIEmbeddingProvider
from backend.rag.factory import RAGFactory, get_rag_factory
from backend.rag.ingestion import DocumentIngestionPipeline
from backend.rag.retrieval import RAGRetriever
from backend.rag.splitter import TokenAwareTextSplitter
from backend.rag.store import VectorStore


def test_factory_creates_embedding_provider():
    """Test factory creates embedding provider correctly."""
    settings = Settings(openai_api_key="test-key-123")
    factory = RAGFactory(settings)

    provider = factory.create_embedding_provider()

    assert isinstance(provider, OpenAIEmbeddingProvider)
    assert provider.model == settings.rag_embedding_model


def test_factory_raises_on_missing_api_key():
    """Test factory raises error when OpenAI API key not configured."""
    settings = Settings(openai_api_key=None)
    factory = RAGFactory(settings)

    with pytest.raises(ValueError) as exc_info:
        factory.create_embedding_provider()

    assert "OpenAI API key not configured" in str(exc_info.value)


def test_factory_creates_vector_store():
    """Test factory creates vector store instance."""
    factory = RAGFactory()

    store = factory.create_vector_store()

    assert isinstance(store, VectorStore)


def test_factory_creates_text_splitter():
    """Test factory creates configured text splitter."""
    settings = Settings(
        rag_chunk_size=1024,
        rag_chunk_overlap=128,
        llm_model="gpt-4",
    )
    factory = RAGFactory(settings)

    splitter = factory.create_text_splitter()

    assert isinstance(splitter, TokenAwareTextSplitter)
    assert splitter.chunk_size == 1024
    assert splitter.chunk_overlap == 128
    assert splitter.model == "gpt-4"


def test_factory_creates_retriever():
    """Test factory creates configured RAG retriever."""
    settings = Settings(
        openai_api_key="test-key",
        rag_top_k=10,
        rag_mmr_diversity=0.8,
        rag_min_similarity=0.6,
    )
    factory = RAGFactory(settings)

    retriever = factory.create_retriever()

    assert isinstance(retriever, RAGRetriever)
    assert retriever.top_k == 10
    assert retriever.mmr_diversity == 0.8
    assert retriever.min_similarity == 0.6


def test_factory_retriever_raises_on_missing_api_key():
    """Test retriever creation fails without API key."""
    settings = Settings(openai_api_key=None)
    factory = RAGFactory(settings)

    with pytest.raises(ValueError) as exc_info:
        factory.create_retriever()

    assert "OpenAI API key not configured" in str(exc_info.value)


def test_factory_creates_ingestion_pipeline():
    """Test factory creates configured ingestion pipeline."""
    settings = Settings(openai_api_key="test-key")
    factory = RAGFactory(settings)

    pipeline = factory.create_ingestion_pipeline()

    assert isinstance(pipeline, DocumentIngestionPipeline)
    assert isinstance(pipeline.embedding_provider, OpenAIEmbeddingProvider)
    assert isinstance(pipeline.vector_store, VectorStore)
    assert isinstance(pipeline.text_splitter, TokenAwareTextSplitter)


def test_factory_ingestion_pipeline_raises_on_missing_api_key():
    """Test ingestion pipeline creation fails without API key."""
    settings = Settings(openai_api_key=None)
    factory = RAGFactory(settings)

    with pytest.raises(ValueError) as exc_info:
        factory.create_ingestion_pipeline()

    assert "OpenAI API key not configured" in str(exc_info.value)


def test_factory_uses_default_settings():
    """Test factory uses global settings when none provided."""
    factory = RAGFactory()

    assert factory.settings is not None
    # Should use default settings
    assert factory.settings.rag_chunk_size == 512  # Default value


def test_factory_uses_custom_settings():
    """Test factory uses provided settings."""
    custom_settings = Settings(
        openai_api_key="custom-key",
        rag_chunk_size=2048,
    )
    factory = RAGFactory(custom_settings)

    assert factory.settings is custom_settings
    assert factory.settings.rag_chunk_size == 2048


def test_get_rag_factory_singleton():
    """Test get_rag_factory returns cached instance."""
    # Clear any existing cache
    get_rag_factory.cache_clear()

    factory1 = get_rag_factory()
    factory2 = get_rag_factory()

    # Should return same instance due to lru_cache
    assert factory1 is factory2


def test_get_rag_factory_creates_new_instance():
    """Test get_rag_factory creates new instance when cache cleared."""
    get_rag_factory.cache_clear()
    factory1 = get_rag_factory()

    get_rag_factory.cache_clear()
    factory2 = get_rag_factory()

    # Should be different instances after cache clear
    assert factory1 is not factory2


def test_factory_embedding_provider_configuration():
    """Test embedding provider receives correct configuration."""
    settings = Settings(
        openai_api_key="test-embedding-key",
        rag_embedding_model="text-embedding-3-large",
        llm_timeout=60,
        llm_max_retries=5,
    )
    factory = RAGFactory(settings)

    provider = factory.create_embedding_provider()

    assert provider.model == "text-embedding-3-large"
    # Timeout and max_retries are passed to the OpenAI client
    assert provider.client.timeout is not None
    assert provider.client.max_retries is not None


def test_factory_creates_components_independently():
    """Test factory creates independent component instances."""
    settings = Settings(openai_api_key="test-key")
    factory = RAGFactory(settings)

    # Create multiple instances of same component type
    splitter1 = factory.create_text_splitter()
    splitter2 = factory.create_text_splitter()
    store1 = factory.create_vector_store()
    store2 = factory.create_vector_store()

    # Should be different instances
    assert splitter1 is not splitter2
    assert store1 is not store2


def test_factory_all_components_with_valid_config():
    """Test factory can create all components with valid configuration."""
    settings = Settings(
        openai_api_key="comprehensive-test-key",
        rag_embedding_model="text-embedding-3-small",
        rag_chunk_size=512,
        rag_chunk_overlap=50,
        rag_top_k=5,
        rag_mmr_diversity=0.7,
        rag_min_similarity=0.5,
        llm_model="gpt-4o-mini",
        llm_timeout=30,
        llm_max_retries=3,
    )
    factory = RAGFactory(settings)

    # Should successfully create all component types
    embedding_provider = factory.create_embedding_provider()
    vector_store = factory.create_vector_store()
    text_splitter = factory.create_text_splitter()
    retriever = factory.create_retriever()
    pipeline = factory.create_ingestion_pipeline()

    assert all([
        isinstance(embedding_provider, OpenAIEmbeddingProvider),
        isinstance(vector_store, VectorStore),
        isinstance(text_splitter, TokenAwareTextSplitter),
        isinstance(retriever, RAGRetriever),
        isinstance(pipeline, DocumentIngestionPipeline),
    ])
