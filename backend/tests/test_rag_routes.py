"""Tests for RAG API routes."""

import pytest
from unittest.mock import AsyncMock, MagicMock, patch
from io import BytesIO

from backend.api.schemas.rag import (
    IngestTextRequest,
    IngestUrlRequest,
    SearchRequest,
)


@pytest.mark.asyncio
async def test_ingest_text_success():
    """Test successful text ingestion endpoint."""
    from backend.api.routes.rag import ingest_text

    # Mock dependencies
    with patch('backend.api.routes.rag.get_rag_factory') as mock_get_factory, \
         patch('backend.api.routes.rag.VectorStore') as mock_vector_store:

        # Setup mocks
        mock_pipeline = MagicMock()
        mock_pipeline.ingest_text = AsyncMock(return_value="doc-123")

        mock_factory = MagicMock()
        mock_factory.create_ingestion_pipeline.return_value = mock_pipeline
        mock_get_factory.return_value = mock_factory

        mock_store = MagicMock()
        mock_document = MagicMock()
        mock_document.title = "Test Document"
        mock_store.get_document = AsyncMock(return_value=mock_document)
        mock_store.get_chunks_by_document = AsyncMock(return_value=[1, 2, 3])
        mock_vector_store.return_value = mock_store

        # Test request
        request = IngestTextRequest(
            text="This is test content for ingestion.",
            title="Test Document",
            metadata={"author": "test"}
        )

        # Call endpoint
        response = await ingest_text(request)

        # Verify response
        assert response.document_id == "doc-123"
        assert response.title == "Test Document"
        assert response.source_type == "text"
        assert response.chunks_created == 3
        assert "Successfully ingested" in response.message

        # Verify pipeline was called correctly
        mock_pipeline.ingest_text.assert_called_once_with(
            text="This is test content for ingestion.",
            title="Test Document",
            metadata={"author": "test"}
        )


@pytest.mark.asyncio
async def test_ingest_text_validation_error():
    """Test text ingestion with invalid input."""
    # Test empty text validation
    with pytest.raises(ValueError, match="Text cannot be empty"):
        IngestTextRequest(text="   ", title="Empty")

    # Test text too long
    with pytest.raises(ValueError):
        IngestTextRequest(text="x" * 1000001, title="Too Long")


@pytest.mark.asyncio
async def test_ingest_url_success():
    """Test successful URL ingestion endpoint."""
    from backend.api.routes.rag import ingest_url

    with patch('backend.api.routes.rag.get_rag_factory') as mock_get_factory, \
         patch('backend.api.routes.rag.VectorStore') as mock_vector_store:

        # Setup mocks
        mock_pipeline = MagicMock()
        mock_pipeline.ingest_url = AsyncMock(return_value="doc-456")

        mock_factory = MagicMock()
        mock_factory.create_ingestion_pipeline.return_value = mock_pipeline
        mock_get_factory.return_value = mock_factory

        mock_store = MagicMock()
        mock_document = MagicMock()
        mock_document.title = "Web Page"
        mock_store.get_document = AsyncMock(return_value=mock_document)
        mock_store.get_chunks_by_document = AsyncMock(return_value=[1, 2])
        mock_vector_store.return_value = mock_store

        # Test request
        request = IngestUrlRequest(url="https://example.com/article", timeout=30)

        # Call endpoint
        response = await ingest_url(request)

        # Verify response
        assert response.document_id == "doc-456"
        assert response.title == "Web Page"
        assert response.source_type == "url"
        assert response.chunks_created == 2

        # Verify pipeline was called
        mock_pipeline.ingest_url.assert_called_once()


@pytest.mark.asyncio
async def test_ingest_url_validation():
    """Test URL validation."""
    # Invalid URL scheme
    with pytest.raises(ValueError, match="must start with http"):
        IngestUrlRequest(url="ftp://example.com")

    # Empty URL
    with pytest.raises(ValueError, match="URL cannot be empty"):
        IngestUrlRequest(url="   ")


@pytest.mark.asyncio
async def test_ingest_file_success():
    """Test successful file ingestion endpoint."""
    from backend.api.routes.rag import ingest_file

    with patch('backend.api.routes.rag.get_rag_factory') as mock_get_factory, \
         patch('backend.api.routes.rag.VectorStore') as mock_vector_store:

        # Setup mocks
        mock_pipeline = MagicMock()
        mock_pipeline.ingest_file = AsyncMock(return_value="doc-789")

        mock_factory = MagicMock()
        mock_factory.create_ingestion_pipeline.return_value = mock_pipeline
        mock_get_factory.return_value = mock_factory

        mock_store = MagicMock()
        mock_document = MagicMock()
        mock_document.title = "test.pdf"
        mock_store.get_document = AsyncMock(return_value=mock_document)
        mock_store.get_chunks_by_document = AsyncMock(return_value=[1, 2, 3, 4])
        mock_vector_store.return_value = mock_store

        # Create mock file
        file_content = b"Test PDF content"
        mock_file = MagicMock()
        mock_file.file = BytesIO(file_content)
        mock_file.filename = "test.pdf"

        # Call endpoint
        response = await ingest_file(mock_file)

        # Verify response
        assert response.document_id == "doc-789"
        assert response.source_type == "file"
        assert response.chunks_created == 4


@pytest.mark.asyncio
async def test_search_success():
    """Test successful RAG search endpoint."""
    from backend.api.routes.rag import search

    with patch('backend.api.routes.rag.get_rag_factory') as mock_get_factory:
        # Setup mocks
        mock_retriever = MagicMock()

        # Mock retrieved contexts
        mock_context = MagicMock()
        mock_context.text = "Relevant content"
        mock_context.document_id = "doc-123"
        mock_context.document_title = "Test Doc"
        mock_context.source_uri = "https://example.com"
        mock_context.chunk_id = 1
        mock_context.span_idx = 0
        mock_context.similarity_score = 0.92

        mock_retriever.retrieve = AsyncMock(return_value=[mock_context])
        mock_retriever.get_unique_sources = MagicMock(return_value=[
            {
                "document_id": "doc-123",
                "title": "Test Doc",
                "uri": "https://example.com"
            }
        ])

        mock_factory = MagicMock()
        mock_factory.create_retriever.return_value = mock_retriever
        mock_get_factory.return_value = mock_factory

        # Test request
        request = SearchRequest(
            query="test query",
            top_k=5,
            use_mmr=True
        )

        # Call endpoint
        response = await search(request)

        # Verify response
        assert response.query == "test query"
        assert len(response.results) == 1
        assert response.total_results == 1
        assert response.results[0].text == "Relevant content"
        assert response.results[0].similarity_score == 0.92
        assert len(response.sources) == 1

        # Verify retriever was called correctly
        mock_retriever.retrieve.assert_called_once_with(
            query="test query",
            top_k=5,
            use_mmr=True,
            document_ids=None
        )


@pytest.mark.asyncio
async def test_search_with_filters():
    """Test search with document ID filters."""
    from backend.api.routes.rag import search

    with patch('backend.api.routes.rag.get_rag_factory') as mock_get_factory:
        mock_retriever = MagicMock()
        mock_retriever.retrieve = AsyncMock(return_value=[])
        mock_retriever.get_unique_sources = MagicMock(return_value=[])

        mock_factory = MagicMock()
        mock_factory.create_retriever.return_value = mock_retriever
        mock_get_factory.return_value = mock_factory

        request = SearchRequest(
            query="filtered query",
            top_k=3,
            use_mmr=False,
            document_ids=["doc-1", "doc-2"]
        )

        await search(request)

        # Verify filters were passed
        mock_retriever.retrieve.assert_called_once()
        call_args = mock_retriever.retrieve.call_args
        assert call_args.kwargs['document_ids'] == ["doc-1", "doc-2"]
        assert call_args.kwargs['use_mmr'] is False


@pytest.mark.asyncio
async def test_search_validation():
    """Test search request validation."""
    # Empty query
    with pytest.raises(ValueError, match="Query cannot be empty"):
        SearchRequest(query="   ")

    # Invalid top_k
    with pytest.raises(ValueError):
        SearchRequest(query="test", top_k=0)

    with pytest.raises(ValueError):
        SearchRequest(query="test", top_k=100)


@pytest.mark.asyncio
async def test_ingest_text_ingestion_error():
    """Test text ingestion handling IngestionError."""
    from backend.api.routes.rag import ingest_text
    from backend.rag.ingestion import IngestionError
    from fastapi import HTTPException

    with patch('backend.api.routes.rag.get_rag_factory') as mock_get_factory:
        mock_pipeline = MagicMock()
        mock_pipeline.ingest_text = AsyncMock(
            side_effect=IngestionError("Failed to generate embeddings")
        )

        mock_factory = MagicMock()
        mock_factory.create_ingestion_pipeline.return_value = mock_pipeline
        mock_get_factory.return_value = mock_factory

        request = IngestTextRequest(text="Test content")

        # Should raise HTTPException with 400 status
        with pytest.raises(HTTPException) as exc_info:
            await ingest_text(request)

        assert exc_info.value.status_code == 400
        assert "Failed to generate embeddings" in str(exc_info.value.detail)


@pytest.mark.asyncio
async def test_search_internal_error():
    """Test search handling internal errors."""
    from backend.api.routes.rag import search
    from fastapi import HTTPException

    with patch('backend.api.routes.rag.get_rag_factory') as mock_get_factory:
        mock_retriever = MagicMock()
        mock_retriever.retrieve = AsyncMock(
            side_effect=Exception("Database connection failed")
        )

        mock_factory = MagicMock()
        mock_factory.create_retriever.return_value = mock_retriever
        mock_get_factory.return_value = mock_factory

        request = SearchRequest(query="test query")

        # Should raise HTTPException with 500 status
        with pytest.raises(HTTPException) as exc_info:
            await search(request)

        assert exc_info.value.status_code == 500
        # Centralized error handler returns generic message in non-dev environments
        assert exc_info.value.detail in ["An unexpected error occurred", "Database connection failed"]


@pytest.mark.asyncio
async def test_embedding_provider_not_configured():
    """Test handling missing OpenAI API key via factory."""
    from backend.api.routes.rag import ingest_text
    from backend.api.schemas.rag import IngestTextRequest
    from fastapi import HTTPException

    with patch('backend.api.routes.rag.get_rag_factory') as mock_get_factory:
        # Mock factory to raise ValueError when OpenAI API key is not configured
        mock_factory = MagicMock()
        mock_factory.create_ingestion_pipeline.side_effect = ValueError("OpenAI API key not configured")
        mock_get_factory.return_value = mock_factory

        request = IngestTextRequest(text="Test content")

        # Should raise HTTPException with 503 status (Service Unavailable)
        with pytest.raises(HTTPException) as exc_info:
            await ingest_text(request)

        assert exc_info.value.status_code == 503
        assert "RAG service unavailable" in str(exc_info.value.detail)
        assert "OpenAI API key not configured" in str(exc_info.value.detail)
