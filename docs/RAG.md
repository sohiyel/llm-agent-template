# RAG (Retrieval-Augmented Generation) - S4 Implementation

## Overview

The RAG system provides document ingestion, vector storage, and semantic retrieval capabilities to enhance the LLM agent with external knowledge.

## Features

### Implemented (S4)

- ✅ **Document Ingestion**
  - Plain text ingestion
  - PDF file support
  - URL content fetching and parsing
  - Deduplication by checksum

- ✅ **Text Processing**
  - Token-aware text splitting
  - Configurable chunk size and overlap
  - Maintains document structure

- ✅ **Vector Storage (pgvector)**
  - Document and chunk models
  - Embedding storage with vector similarity search
  - Efficient indexing with IVFFlat

- ✅ **Retrieval**
  - Top-k similarity search
  - MMR (Maximal Marginal Relevance) for diversity
  - Citation packaging with source metadata

- ✅ **Chat Integration**
  - Automatic context injection when RAG is enabled
  - Citation tracking in responses
  - Toggle RAG on/off per request

## API Endpoints

### Ingestion

#### `POST /rag/ingest/text`
Ingest plain text into the knowledge base.

**Request:**
```json
{
  "text": "Your document text here...",
  "title": "Optional document title",
  "metadata": {"key": "value"}
}
```

**Response:**
```json
{
  "document_id": "uuid-here",
  "title": "Document Title",
  "source_type": "text",
  "chunks_created": 5,
  "message": "Successfully ingested..."
}
```

#### `POST /rag/ingest/url`
Fetch and ingest content from a URL.

**Request:**
```json
{
  "url": "https://example.com/article",
  "timeout": 30
}
```

#### `POST /rag/ingest/file`
Upload and ingest a file (PDF or text).

**Request:**
- Multipart form data with file upload

### Search

#### `POST /rag/search`
Test endpoint for semantic search (developer use).

**Request:**
```json
{
  "query": "What is machine learning?",
  "top_k": 5,
  "use_mmr": true,
  "document_ids": ["optional-filter"]
}
```

**Response:**
```json
{
  "query": "What is machine learning?",
  "results": [
    {
      "text": "Retrieved chunk text...",
      "document_id": "uuid",
      "document_title": "Doc Title",
      "source_uri": "https://...",
      "chunk_id": 123,
      "span_idx": 0,
      "similarity_score": 0.85
    }
  ],
  "total_results": 5,
  "sources": [...]
}
```

### Chat with RAG

#### `POST /chat`
Send a chat message with RAG enabled.

**Request:**
```json
{
  "message": "Explain machine learning",
  "enable_rag": true,
  "session_id": "optional"
}
```

**Response includes citations:**
```json
{
  "message": "Based on the knowledge base...",
  "citations": [
    {
      "document_id": "uuid",
      "title": "ML Guide",
      "uri": "https://..."
    }
  ],
  ...
}
```

## Configuration

Add to your `.env` file:

```bash
# RAG Configuration
RAG_ENABLED=true
RAG_EMBEDDING_MODEL=text-embedding-ada-002
RAG_EMBEDDING_DIMENSION=1536
RAG_CHUNK_SIZE=512
RAG_CHUNK_OVERLAP=50
RAG_TOP_K=5
RAG_MMR_DIVERSITY=0.3
RAG_MIN_SIMILARITY=0.0
```

### Configuration Parameters

- **RAG_ENABLED**: Enable/disable RAG system
- **RAG_EMBEDDING_MODEL**: OpenAI embedding model to use
- **RAG_CHUNK_SIZE**: Maximum tokens per chunk
- **RAG_CHUNK_OVERLAP**: Overlapping tokens between chunks
- **RAG_TOP_K**: Number of results to retrieve
- **RAG_MMR_DIVERSITY**: MMR diversity parameter (0=no diversity, 1=max diversity)
- **RAG_MIN_SIMILARITY**: Minimum similarity threshold for results

## Architecture

### Components

1. **Embeddings** (`backend/rag/embeddings.py`)
   - Provider interface for embeddings
   - OpenAI implementation with retry logic

2. **Text Splitter** (`backend/rag/splitter.py`)
   - Token-aware chunking
   - Configurable size and overlap
   - Preserves document structure

3. **Vector Store** (`backend/rag/store.py`)
   - Document and chunk management
   - pgvector similarity search
   - Efficient indexing

4. **Ingestion Pipeline** (`backend/rag/ingestion.py`)
   - Text, file, and URL support
   - Checksum-based deduplication
   - Automatic embedding generation

5. **Retrieval** (`backend/rag/retrieval.py`)
   - Top-k similarity search
   - MMR for diversity
   - Citation formatting

## Database Schema

### Documents Table
```sql
CREATE TABLE documents (
    id VARCHAR(255) PRIMARY KEY,
    owner VARCHAR(255),
    title VARCHAR(500),
    source_type VARCHAR(50),
    source_uri TEXT,
    storage_uri TEXT,
    checksum VARCHAR(64),
    metadata_json TEXT,
    created_at TIMESTAMP
);
```

### Chunks Table
```sql
CREATE TABLE chunks (
    id INTEGER PRIMARY KEY,
    document_id VARCHAR(255) REFERENCES documents(id),
    text TEXT,
    embedding vector(1536),
    span_start INTEGER,
    span_end INTEGER,
    span_idx INTEGER,
    token_count INTEGER,
    created_at TIMESTAMP
);
```

## Testing

Run RAG tests:

```bash
# Unit tests for splitter
pytest backend/tests/test_rag_splitter.py

# Integration tests
pytest backend/tests/test_rag_integration.py

# Chat with RAG
pytest backend/tests/test_chat_with_rag.py

# All RAG tests
pytest backend/tests/test_rag*.py
```

## Migration

Apply RAG database migrations:

```bash
make migrate
```

This will:
1. Enable pgvector extension
2. Create documents table
3. Create chunks table with vector column
4. Create similarity search indexes

## Usage Example

1. **Ingest a document:**
```bash
curl -X POST http://localhost:8001/rag/ingest/text \
  -H "Content-Type: application/json" \
  -d '{"text": "Machine learning is awesome...", "title": "ML Intro"}'
```

2. **Chat with RAG:**
```bash
curl -X POST http://localhost:8001/chat \
  -H "Content-Type: application/json" \
  -d '{"message": "What is machine learning?", "enable_rag": true}'
```

3. **Test retrieval:**
```bash
curl -X POST http://localhost:8001/rag/search \
  -H "Content-Type: application/json" \
  -d '{"query": "machine learning", "top_k": 3}'
```

## Troubleshooting

### pgvector extension not available
Ensure you're using the `ankane/pgvector` Docker image for the database.

### Embeddings failing
Check your `OPENAI_API_KEY` is set correctly in `.env`.

### No results from retrieval
- Ensure documents are ingested first
- Check `RAG_MIN_SIMILARITY` threshold
- Verify database has chunks with embeddings

### High latency
- Reduce `RAG_TOP_K` for faster searches
- Disable MMR (`use_mmr: false`) for simple similarity search
- Check database indexes are created

## Next Steps (S5+)

- [ ] Web Search tool integration
- [ ] Additional embedding providers (local models)
- [ ] Advanced chunking strategies
- [ ] Hybrid search (keyword + semantic)
- [ ] Re-ranking models
- [ ] Metadata filtering
