"""RAG ingestion and search endpoints."""

import logging
from typing import Annotated

from fastapi import APIRouter, File, HTTPException, UploadFile

from backend.api.errors import handle_provider_errors
from backend.api.schemas.rag import (
    IngestResponse,
    IngestTextRequest,
    IngestUrlRequest,
    SearchRequest,
    SearchResponse,
    SearchResult,
)
from backend.rag import VectorStore, get_rag_factory

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/rag", tags=["rag"])


async def _build_ingest_response(document_id: str, source_type: str) -> IngestResponse:
    """Build ingestion response with document metadata.

    Args:
        document_id: ID of ingested document
        source_type: Type of source (text, url, file)

    Returns:
        Ingestion response with document metadata
    """
    vector_store = VectorStore()
    document = await vector_store.get_document(document_id)
    chunks = await vector_store.get_chunks_by_document(document_id)

    return IngestResponse(
        document_id=document_id,
        title=document.title if document else None,
        source_type=source_type,
        chunks_created=len(chunks),
        message=f"Successfully ingested {source_type} with {len(chunks)} chunks",
    )


@router.post("/ingest/text", response_model=IngestResponse)
@handle_provider_errors("POST /rag/ingest/text")
async def ingest_text(request: IngestTextRequest) -> IngestResponse:
    """Ingest plain text into the RAG system.

    Args:
        request: Text ingestion request

    Returns:
        Ingestion response with document ID and metadata

    Raises:
        HTTPException: If ingestion fails
    """
    logger.info("Ingesting text document (length: %d chars)", len(request.text))

    try:
        factory = get_rag_factory()
        pipeline = factory.create_ingestion_pipeline()
    except ValueError as e:
        logger.error("RAG factory initialization failed: %s", str(e))
        raise HTTPException(
            status_code=503,
            detail=f"RAG service unavailable: {str(e)}"
        )

    document_id = await pipeline.ingest_text(
        text=request.text,
        title=request.title,
        metadata=request.metadata,
    )

    return await _build_ingest_response(document_id, "text")


@router.post("/ingest/url", response_model=IngestResponse)
@handle_provider_errors("POST /rag/ingest/url")
async def ingest_url(request: IngestUrlRequest) -> IngestResponse:
    """Ingest content from a URL into the RAG system.

    Args:
        request: URL ingestion request

    Returns:
        Ingestion response with document ID and metadata

    Raises:
        HTTPException: If ingestion fails
    """
    logger.info("Ingesting content from URL: %s", request.url)

    try:
        factory = get_rag_factory()
        pipeline = factory.create_ingestion_pipeline()
    except ValueError as e:
        logger.error("RAG factory initialization failed: %s", str(e))
        raise HTTPException(
            status_code=503,
            detail=f"RAG service unavailable: {str(e)}"
        )

    document_id = await pipeline.ingest_url(
        url=request.url,
        timeout=request.timeout,
    )

    return await _build_ingest_response(document_id, "url")


@router.post("/ingest/file", response_model=IngestResponse)
@handle_provider_errors("POST /rag/ingest/file")
async def ingest_file(file: Annotated[UploadFile, File()]) -> IngestResponse:
    """Ingest a file (PDF or text) into the RAG system.

    Args:
        file: Uploaded file

    Returns:
        Ingestion response with document ID and metadata

    Raises:
        HTTPException: If ingestion fails
    """
    logger.info("Ingesting file: %s", file.filename)

    try:
        factory = get_rag_factory()
        pipeline = factory.create_ingestion_pipeline()
    except ValueError as e:
        logger.error("RAG factory initialization failed: %s", str(e))
        raise HTTPException(
            status_code=503,
            detail=f"RAG service unavailable: {str(e)}"
        )

    document_id = await pipeline.ingest_file(
        file=file.file,
        filename=file.filename or "unknown",
    )

    return await _build_ingest_response(document_id, "file")


@router.post("/search", response_model=SearchResponse)
@handle_provider_errors("POST /rag/search")
async def search(request: SearchRequest) -> SearchResponse:
    """Search for relevant documents using RAG retrieval.

    This is a developer test endpoint for testing RAG retrieval.

    Args:
        request: Search request

    Returns:
        Search response with results and sources

    Raises:
        HTTPException: If search fails
    """
    logger.info("RAG search query: %s (top_k=%d)", request.query[:100], request.top_k)

    try:
        factory = get_rag_factory()
        retriever = factory.create_retriever()
    except ValueError as e:
        logger.error("RAG factory initialization failed: %s", str(e))
        raise HTTPException(
            status_code=503,
            detail=f"RAG service unavailable: {str(e)}"
        )

    contexts = await retriever.retrieve(
        query=request.query,
        top_k=request.top_k,
        use_mmr=request.use_mmr,
        document_ids=request.document_ids,
    )

    # Convert to response format
    results = [
        SearchResult(
            text=ctx.text,
            document_id=ctx.document_id,
            document_title=ctx.document_title,
            source_uri=ctx.source_uri,
            chunk_id=ctx.chunk_id,
            span_idx=ctx.span_idx,
            similarity_score=ctx.similarity_score,
        )
        for ctx in contexts
    ]

    # Get unique sources
    sources = retriever.get_unique_sources(contexts)

    return SearchResponse(
        query=request.query,
        results=results,
        total_results=len(results),
        sources=sources,
    )
