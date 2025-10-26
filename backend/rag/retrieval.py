"""Retrieval logic for RAG with top-k and MMR."""

import logging
from dataclasses import dataclass
from typing import List, Optional

import numpy as np

from backend.rag.embeddings import EmbeddingProvider, cosine_similarity
from backend.rag.models import Chunk
from backend.rag.store import VectorStore

logger = logging.getLogger(__name__)


@dataclass
class RetrievedContext:
    """Retrieved context with citation information."""

    text: str
    document_id: str
    document_title: Optional[str]
    source_uri: Optional[str]
    chunk_id: int
    span_idx: int
    similarity_score: float

    def to_citation(self) -> str:
        """Format as citation string.

        Returns:
            Formatted citation
        """
        source = self.source_uri or self.document_id
        title = self.document_title or "Unknown"
        return f"[{title}]({source})"


class RAGRetriever:
    """Retriever for RAG using vector similarity and MMR."""

    def __init__(
        self,
        embedding_provider: EmbeddingProvider,
        vector_store: VectorStore,
        top_k: int = 5,
        mmr_diversity: float = 0.3,
        min_similarity: float = 0.0,
    ):
        """Initialize RAG retriever.

        Args:
            embedding_provider: Provider for generating query embeddings
            vector_store: Vector store for searching
            top_k: Number of results to return
            mmr_diversity: MMR diversity parameter (0=no diversity, 1=max diversity)
            min_similarity: Minimum similarity threshold
        """
        self.embedding_provider = embedding_provider
        self.vector_store = vector_store
        self.top_k = top_k
        self.mmr_diversity = mmr_diversity
        self.min_similarity = min_similarity

    async def retrieve(
        self,
        query: str,
        top_k: Optional[int] = None,
        use_mmr: bool = True,
        document_ids: Optional[List[str]] = None,
    ) -> List[RetrievedContext]:
        """Retrieve relevant contexts for a query.

        Args:
            query: Query text
            top_k: Number of results (overrides default)
            use_mmr: Whether to use MMR for diversity
            document_ids: Optional list of document IDs to filter by

        Returns:
            List of RetrievedContext objects with citations
        """
        if not query or not query.strip():
            return []

        k = top_k if top_k is not None else self.top_k

        logger.debug("Retrieving contexts for query: %s (top_k=%d, mmr=%s)", query[:100], k, use_mmr)

        # Generate query embedding
        query_embedding = await self.embedding_provider.embed_text(query)

        # Search for similar chunks (fetch more if using MMR)
        search_k = k * 3 if use_mmr else k
        results = await self.vector_store.search_similar(
            query_embedding=query_embedding,
            top_k=search_k,
            document_ids=document_ids,
            min_similarity=self.min_similarity,
        )

        if not results:
            logger.debug("No results found for query")
            return []

        # Apply MMR if requested
        if use_mmr and len(results) > k:
            logger.debug("Applying MMR with diversity=%.2f", self.mmr_diversity)
            results = self._apply_mmr(
                query_embedding=query_embedding,
                candidates=results,
                top_k=k,
                diversity=self.mmr_diversity,
            )
        else:
            # Just take top-k
            results = results[:k]

        # Convert to RetrievedContext with citations
        contexts = []
        for chunk, similarity in results:
            # Get document info for citation
            document = await self.vector_store.get_document(chunk.document_id)

            context = RetrievedContext(
                text=chunk.text,
                document_id=chunk.document_id,
                document_title=document.title if document else None,
                source_uri=document.source_uri if document else None,
                chunk_id=chunk.id,
                span_idx=chunk.span_idx,
                similarity_score=similarity,
            )
            contexts.append(context)

        logger.info(
            "Retrieved %d contexts (similarity range: %.3f-%.3f)",
            len(contexts),
            contexts[-1].similarity_score if contexts else 0,
            contexts[0].similarity_score if contexts else 0,
        )

        return contexts

    def _apply_mmr(
        self,
        query_embedding: List[float],
        candidates: List[tuple[Chunk, float]],
        top_k: int,
        diversity: float = 0.3,
    ) -> List[tuple[Chunk, float]]:
        """Apply Maximal Marginal Relevance (MMR) for diversity.

        MMR balances relevance to query with diversity from already selected items.
        Formula: MMR = λ * similarity(query, candidate) - (1-λ) * max_similarity(candidate, selected)

        Args:
            query_embedding: Query embedding vector
            candidates: List of (Chunk, similarity_score) tuples
            top_k: Number of results to return
            diversity: Diversity parameter (0=no diversity, 1=max diversity)

        Returns:
            List of (Chunk, similarity_score) tuples with diversity
        """
        if not candidates or top_k <= 0:
            return []

        # Extract embeddings and chunks
        chunk_embeddings = []
        chunks = []
        initial_scores = []

        for chunk, score in candidates:
            if chunk.embedding is not None:
                chunk_embeddings.append(chunk.embedding)
                chunks.append(chunk)
                initial_scores.append(score)

        if not chunk_embeddings:
            return candidates[:top_k]

        # Convert to numpy for efficient computation
        candidate_vecs = np.array(chunk_embeddings)

        # Initialize selected and remaining
        selected_indices = []
        remaining_indices = list(range(len(chunks)))

        # First selection: highest similarity to query
        first_idx = remaining_indices[np.argmax(initial_scores)]
        selected_indices.append(first_idx)
        remaining_indices.remove(first_idx)

        # Iteratively select based on MMR
        while len(selected_indices) < top_k and remaining_indices:
            mmr_scores = []

            for idx in remaining_indices:
                candidate_vec = candidate_vecs[idx]

                # Relevance to query
                query_sim = initial_scores[idx]

                # Max similarity to already selected
                max_selected_sim = 0.0
                for selected_idx in selected_indices:
                    selected_vec = candidate_vecs[selected_idx]
                    sim = cosine_similarity(candidate_vec.tolist(), selected_vec.tolist())
                    max_selected_sim = max(max_selected_sim, sim)

                # MMR score: balance relevance and diversity
                mmr_score = (1 - diversity) * query_sim - diversity * max_selected_sim
                mmr_scores.append((idx, mmr_score))

            # Select candidate with highest MMR score
            best_idx, best_score = max(mmr_scores, key=lambda x: x[1])
            selected_indices.append(best_idx)
            remaining_indices.remove(best_idx)

        # Return selected chunks with their original similarity scores
        return [(chunks[idx], initial_scores[idx]) for idx in selected_indices]

    def format_contexts_for_prompt(
        self,
        contexts: List[RetrievedContext],
        include_citations: bool = True,
    ) -> str:
        """Format retrieved contexts for inclusion in prompt.

        Args:
            contexts: List of retrieved contexts
            include_citations: Whether to include citation markers

        Returns:
            Formatted string for prompt
        """
        if not contexts:
            return ""

        formatted_parts = []
        for i, context in enumerate(contexts, 1):
            if include_citations:
                citation = context.to_citation()
                formatted_parts.append(f"[{i}] {context.text}\nSource: {citation}")
            else:
                formatted_parts.append(f"[{i}] {context.text}")

        return "\n\n".join(formatted_parts)

    def get_unique_sources(self, contexts: List[RetrievedContext]) -> List[dict]:
        """Extract unique sources from contexts for citation list.

        Args:
            contexts: List of retrieved contexts

        Returns:
            List of unique source dictionaries
        """
        seen = set()
        sources = []

        for context in contexts:
            source_key = (context.document_id, context.document_title, context.source_uri)
            if source_key not in seen:
                seen.add(source_key)
                sources.append(
                    {
                        "document_id": context.document_id,
                        "title": context.document_title,
                        "uri": context.source_uri,
                    }
                )

        return sources
