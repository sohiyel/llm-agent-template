"""RAG module for document ingestion and retrieval."""

from backend.rag.embeddings import EmbeddingProvider, OpenAIEmbeddingProvider
from backend.rag.factory import RAGFactory, get_rag_factory
from backend.rag.ingestion import DocumentIngestionPipeline, IngestionError
from backend.rag.models import Chunk, Document
from backend.rag.retrieval import RAGRetriever, RetrievedContext
from backend.rag.splitter import TextChunk, TokenAwareTextSplitter
from backend.rag.store import VectorStore

__all__ = [
    "Chunk",
    "Document",
    "DocumentIngestionPipeline",
    "EmbeddingProvider",
    "IngestionError",
    "OpenAIEmbeddingProvider",
    "RAGFactory",
    "RAGRetriever",
    "RetrievedContext",
    "TextChunk",
    "TokenAwareTextSplitter",
    "VectorStore",
    "get_rag_factory",
]
