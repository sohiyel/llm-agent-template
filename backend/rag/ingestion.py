"""Document ingestion pipeline for RAG."""

import hashlib
import logging
import tempfile
import uuid
from pathlib import Path
from typing import BinaryIO, Optional

import requests
from bs4 import BeautifulSoup
from pypdf import PdfReader

from backend.rag.embeddings import EmbeddingProvider
from backend.rag.splitter import TokenAwareTextSplitter
from backend.rag.store import VectorStore

logger = logging.getLogger(__name__)


class IngestionError(Exception):
    """Exception raised during document ingestion."""

    pass


class DocumentIngestionPipeline:
    """Pipeline for ingesting documents into the RAG system."""

    def __init__(
        self,
        embedding_provider: EmbeddingProvider,
        vector_store: VectorStore,
        text_splitter: TokenAwareTextSplitter,
    ):
        """Initialize the ingestion pipeline.

        Args:
            embedding_provider: Provider for generating embeddings
            vector_store: Vector store for persisting documents and chunks
            text_splitter: Text splitter for chunking documents
        """
        self.embedding_provider = embedding_provider
        self.vector_store = vector_store
        self.text_splitter = text_splitter

    async def _ingest_common(
        self,
        text: str,
        checksum: str,
        title: str,
        source_type: str,
        source_uri: Optional[str],
        metadata: Optional[dict],
        owner: Optional[str],
        context: str,
    ) -> str:
        """Common ingestion logic for all document types.

        Args:
            text: Text content to ingest
            checksum: Document checksum for deduplication
            title: Document title
            source_type: Type of source (text, file, url)
            source_uri: URI of the source
            metadata: Optional metadata dictionary
            owner: Optional owner identifier
            context: Context string for logging (e.g., "text", "file foo.pdf", "URL example.com")

        Returns:
            Document ID

        Raises:
            IngestionError: If ingestion fails
        """
        # Check if document already exists
        existing = await self.vector_store.get_document_by_checksum(checksum)
        if existing:
            logger.info("Document already exists with checksum %s, skipping", checksum)
            return existing.id

        # Generate document ID
        document_id = str(uuid.uuid4())

        # Split text into chunks
        chunks = self.text_splitter.split_text(text)
        if not chunks:
            raise IngestionError(f"No chunks generated from {context}")

        logger.debug("Split %s into %d chunks", context, len(chunks))

        # Generate embeddings for all chunks
        chunk_texts = [chunk.text for chunk in chunks]
        embeddings = await self.embedding_provider.embed_texts(chunk_texts)

        logger.debug("Generated %d embeddings", len(embeddings))

        # Create document record
        import json

        metadata_json = json.dumps(metadata) if metadata else None
        await self.vector_store.add_document(
            document_id=document_id,
            title=title,
            source_type=source_type,
            source_uri=source_uri,
            storage_uri=None,
            checksum=checksum,
            metadata_json=metadata_json,
            owner=owner,
        )

        # Store chunks with embeddings
        await self.vector_store.add_chunks(
            document_id=document_id,
            texts=chunk_texts,
            embeddings=embeddings,
            span_starts=[chunk.span_start for chunk in chunks],
            span_ends=[chunk.span_end for chunk in chunks],
            span_indices=[chunk.span_idx for chunk in chunks],
            token_counts=[chunk.token_count for chunk in chunks],
        )

        logger.info(
            "Successfully ingested %s as document %s with %d chunks",
            context,
            document_id,
            len(chunks),
        )

        return document_id

    async def ingest_text(
        self,
        text: str,
        title: Optional[str] = None,
        metadata: Optional[dict] = None,
        owner: Optional[str] = None,
    ) -> str:
        """Ingest plain text.

        Args:
            text: Text content to ingest
            title: Optional document title
            metadata: Optional metadata dictionary
            owner: Optional owner identifier

        Returns:
            Document ID

        Raises:
            IngestionError: If ingestion fails
        """
        try:
            # Calculate checksum for deduplication
            checksum = self._calculate_checksum(text)

            return await self._ingest_common(
                text=text,
                checksum=checksum,
                title=title or "Untitled",
                source_type="text",
                source_uri=None,
                metadata=metadata,
                owner=owner,
                context="text",
            )

        except Exception as e:
            logger.error("Failed to ingest text: %s", str(e))
            raise IngestionError(f"Text ingestion failed: {str(e)}") from e

    async def ingest_file(
        self,
        file: BinaryIO,
        filename: str,
        owner: Optional[str] = None,
    ) -> str:
        """Ingest a file (PDF or text).

        Args:
            file: File object to ingest
            filename: Original filename
            owner: Optional owner identifier

        Returns:
            Document ID

        Raises:
            IngestionError: If ingestion fails
        """
        try:
            # Read file content
            content = file.read()
            checksum = hashlib.sha256(content).hexdigest()

            # Determine file type and extract text
            file_path = Path(filename)
            suffix = file_path.suffix.lower()

            if suffix == ".pdf":
                text = self._extract_pdf_text(content)
                title = file_path.stem
            elif suffix in [".txt", ".md", ".rst"]:
                text = content.decode("utf-8", errors="ignore")
                title = file_path.stem
            else:
                raise IngestionError(f"Unsupported file type: {suffix}")

            if not text or not text.strip():
                raise IngestionError("No text content extracted from file")

            logger.debug("Extracted %d characters from file %s", len(text), filename)

            return await self._ingest_common(
                text=text,
                checksum=checksum,
                title=title,
                source_type="file",
                source_uri=filename,
                metadata=None,
                owner=owner,
                context=f"file {filename}",
            )

        except IngestionError:
            raise
        except Exception as e:
            logger.error("Failed to ingest file %s: %s", filename, str(e))
            raise IngestionError(f"File ingestion failed: {str(e)}") from e

    async def ingest_url(
        self,
        url: str,
        owner: Optional[str] = None,
        timeout: int = 30,
    ) -> str:
        """Ingest content from a URL.

        Args:
            url: URL to fetch and ingest
            owner: Optional owner identifier
            timeout: Request timeout in seconds

        Returns:
            Document ID

        Raises:
            IngestionError: If ingestion fails
        """
        try:
            # Fetch URL content
            logger.debug("Fetching URL: %s", url)
            response = requests.get(url, timeout=timeout, headers={"User-Agent": "RAG-Ingestion-Bot/1.0"})
            response.raise_for_status()

            # Calculate checksum
            checksum = hashlib.sha256(response.content).hexdigest()

            # Parse HTML and extract text
            soup = BeautifulSoup(response.content, "html.parser")

            # Remove script and style elements
            for script in soup(["script", "style"]):
                script.decompose()

            # Get text and title
            text = soup.get_text(separator="\n", strip=True)
            title = soup.title.string if soup.title else url

            if not text or not text.strip():
                raise IngestionError("No text content extracted from URL")

            logger.debug("Extracted %d characters from URL %s", len(text), url)

            return await self._ingest_common(
                text=text,
                checksum=checksum,
                title=title,
                source_type="url",
                source_uri=url,
                metadata=None,
                owner=owner,
                context=f"URL {url}",
            )

        except requests.RequestException as e:
            logger.error("Failed to fetch URL %s: %s", url, str(e))
            raise IngestionError(f"URL fetch failed: {str(e)}") from e
        except IngestionError:
            raise
        except Exception as e:
            logger.error("Failed to ingest URL %s: %s", url, str(e))
            raise IngestionError(f"URL ingestion failed: {str(e)}") from e

    def _extract_pdf_text(self, pdf_content: bytes) -> str:
        """Extract text from PDF content.

        Args:
            pdf_content: PDF file bytes

        Returns:
            Extracted text

        Raises:
            IngestionError: If PDF parsing fails
        """
        try:
            # Write to temp file for PyPDF
            with tempfile.NamedTemporaryFile(suffix=".pdf", delete=False) as tmp:
                tmp.write(pdf_content)
                tmp_path = tmp.name

            # Extract text
            reader = PdfReader(tmp_path)
            text_parts = []

            for page in reader.pages:
                text = page.extract_text()
                if text:
                    text_parts.append(text)

            # Clean up temp file
            Path(tmp_path).unlink()

            return "\n\n".join(text_parts)

        except Exception as e:
            raise IngestionError(f"PDF extraction failed: {str(e)}") from e

    def _calculate_checksum(self, text: str) -> str:
        """Calculate SHA256 checksum of text.

        Args:
            text: Text to hash

        Returns:
            Hex digest of checksum
        """
        return hashlib.sha256(text.encode("utf-8")).hexdigest()
