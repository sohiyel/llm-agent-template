"""Vector store operations for RAG using pgvector."""

import logging
from typing import List, Optional

from sqlalchemy import delete, select, text

from backend.memory.database import get_session
from backend.rag.models import Chunk, Document

logger = logging.getLogger(__name__)


class VectorStore:
    """Vector store for managing documents and chunks with pgvector."""

    async def add_document(
        self,
        document_id: str,
        title: Optional[str],
        source_type: str,
        source_uri: Optional[str],
        storage_uri: Optional[str],
        checksum: str,
        metadata_json: Optional[str] = None,
        owner: Optional[str] = None,
    ) -> Document:
        """Add a new document to the store.

        Args:
            document_id: Unique document identifier
            title: Document title
            source_type: Type of source ('file', 'url', 'text')
            source_uri: Original source URI
            storage_uri: Storage location URI
            checksum: Document checksum for deduplication
            metadata_json: Optional JSON metadata
            owner: Optional owner identifier

        Returns:
            Created Document object
        """
        async with get_session() as session:
            document = Document(
                id=document_id,
                title=title,
                source_type=source_type,
                source_uri=source_uri,
                storage_uri=storage_uri,
                checksum=checksum,
                metadata_json=metadata_json,
                owner=owner,
            )
            session.add(document)
            await session.flush()
            logger.debug("Added document: %s", document_id)
            return document

    async def get_document(self, document_id: str) -> Optional[Document]:
        """Get a document by ID.

        Args:
            document_id: Document identifier

        Returns:
            Document object or None if not found
        """
        async with get_session() as session:
            result = await session.execute(select(Document).where(Document.id == document_id))
            return result.scalar_one_or_none()

    async def get_document_by_checksum(self, checksum: str) -> Optional[Document]:
        """Get a document by checksum (for deduplication).

        Args:
            checksum: Document checksum

        Returns:
            Document object or None if not found
        """
        async with get_session() as session:
            result = await session.execute(select(Document).where(Document.checksum == checksum))
            return result.scalar_one_or_none()

    async def delete_document(self, document_id: str) -> int:
        """Delete a document and its chunks (cascade).

        Args:
            document_id: Document identifier

        Returns:
            Number of chunks deleted (document deletion is implicit via cascade)
        """
        async with get_session() as session:
            # Delete chunks first to get count
            chunk_result = await session.execute(
                delete(Chunk).where(Chunk.document_id == document_id)
            )
            chunks_deleted = chunk_result.rowcount

            # Delete document
            await session.execute(delete(Document).where(Document.id == document_id))

            logger.debug("Deleted document %s and %d chunks", document_id, chunks_deleted)
            return chunks_deleted or 0

    async def add_chunks(
        self,
        document_id: str,
        texts: List[str],
        embeddings: List[List[float]],
        span_starts: List[int],
        span_ends: List[int],
        span_indices: List[int],
        token_counts: Optional[List[int]] = None,
    ) -> List[Chunk]:
        """Add multiple chunks with embeddings to the store.

        Args:
            document_id: Document identifier
            texts: List of chunk texts
            embeddings: List of embedding vectors
            span_starts: List of span start positions
            span_ends: List of span end positions
            span_indices: List of span indices
            token_counts: Optional list of token counts

        Returns:
            List of created Chunk objects
        """
        if not texts or len(texts) != len(embeddings):
            raise ValueError("texts and embeddings must have the same length")

        if token_counts is None:
            token_counts = [None] * len(texts)

        chunks = []
        async with get_session() as session:
            for i, (chunk_text, embedding, start, end, idx, tokens) in enumerate(
                zip(texts, embeddings, span_starts, span_ends, span_indices, token_counts)
            ):
                chunk = Chunk(
                    document_id=document_id,
                    text=chunk_text,
                    embedding=embedding,
                    span_start=start,
                    span_end=end,
                    span_idx=idx,
                    token_count=tokens,
                )
                session.add(chunk)
                chunks.append(chunk)

            await session.flush()
            logger.debug("Added %d chunks for document %s", len(chunks), document_id)

        return chunks

    async def search_similar(
        self,
        query_embedding: List[float],
        top_k: int = 5,
        document_ids: Optional[List[str]] = None,
        min_similarity: float = 0.0,
    ) -> List[tuple[Chunk, float]]:
        """Search for similar chunks using cosine similarity.

        Args:
            query_embedding: Query embedding vector
            top_k: Number of results to return
            document_ids: Optional list of document IDs to filter by
            min_similarity: Minimum similarity threshold (0-1)

        Returns:
            List of (Chunk, similarity_score) tuples, ordered by similarity descending
        """
        async with get_session() as session:
            # Build query with cosine similarity using pgvector
            query = select(
                Chunk,
                (1 - Chunk.embedding.cosine_distance(query_embedding)).label("similarity"),
            ).where(Chunk.embedding.isnot(None))

            # Filter by document IDs if provided
            if document_ids:
                query = query.where(Chunk.document_id.in_(document_ids))

            # Filter by minimum similarity
            if min_similarity > 0:
                query = query.having(
                    text("1 - (embedding <=> CAST(:query_vec AS vector)) >= :min_sim")
                ).params(query_vec=str(query_embedding), min_sim=min_similarity)

            # Order by similarity and limit
            query = query.order_by(text("similarity DESC")).limit(top_k)

            result = await session.execute(query)
            results = [(row[0], float(row[1])) for row in result.all()]

            logger.debug(
                "Vector search found %d results (top_k=%d, min_sim=%.2f)",
                len(results),
                top_k,
                min_similarity,
            )

            return results

    async def get_chunks_by_document(
        self,
        document_id: str,
        limit: Optional[int] = None,
    ) -> List[Chunk]:
        """Get all chunks for a document, ordered by span_idx.

        Args:
            document_id: Document identifier
            limit: Optional limit on number of chunks

        Returns:
            List of Chunk objects
        """
        async with get_session() as session:
            query = (
                select(Chunk)
                .where(Chunk.document_id == document_id)
                .order_by(Chunk.span_idx)
            )

            if limit:
                query = query.limit(limit)

            result = await session.execute(query)
            return list(result.scalars().all())
