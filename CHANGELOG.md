# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.0.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

### Added
- **Row-Level Security (RLS) Implementation** - Complete multi-tenant data isolation
  - Database migration for RLS policies on all tables (sessions, messages, documents, chunks)
  - RLS context management with `rls_context()` context manager
  - RLS-aware methods in MemoryStore: `get_or_create_session_rls()`, `get_messages_rls()`, `add_message_rls()`
  - Configuration options: `SECURITY_RLS_ENABLED`, `SECURITY_RLS_STRICT_MODE`
  - Admin bypass policy for migrations and background jobs
  - Comprehensive test suite (15+ RLS tests)
  - Complete documentation in [docs/RLS.md](docs/RLS.md) covering:
    - Architecture and design patterns
    - Setup and configuration
    - Authentication integration (JWT, sessions)
    - Usage patterns and code examples
    - Testing strategies
    - Performance optimization
    - Troubleshooting guide
  - Updated [docs/Security.md](docs/Security.md) with RLS quick start
  - SQL injection prevention in RLS context setting

---

## [0.1.0] - 2025-10-12

### Summary

First production-ready release of the LLM Agent Template. This release completes all PRD implementation steps (S0-S9), providing a full-stack LLM agent application with:

- Swappable LLM providers (OpenAI with abstract interface)
- PostgreSQL-backed conversation memory with session isolation
- RAG capabilities with pgvector for document retrieval
- Web search tool integration (MCP-style)
- LangSmith observability for tracing and monitoring
- React + TypeScript frontend with chat UI
- Comprehensive security hardening (PII redaction, moderation, rate limiting)
- Production-ready documentation for setup, deployment, and operations

### Added (S9 - Documentation & Release)
- Comprehensive [Deployment Guide](docs/Deploy.md) covering Docker, cloud platforms, backup/restore, and rollback procedures
- Complete [Evaluation Guide](docs/Evaluation.md) with dataset structures, metrics, rubrics, and CI integration
- Enhanced root README with architecture diagram, configuration table, and troubleshooting section
- Complete RAG documentation in [Memory & RAG Guide](docs/Memory-RAG.md) covering ingestion, retrieval, MMR, and best practices
- Version 0.1.0 release with git tag
- Complete documentation quality checks

### Added (S8 - Security & Hardening)
- PII redaction system supporting 7 PII types (email, phone, SSN, credit cards, IP addresses, names, addresses)
- Input moderation with configurable content policies (harassment, hate speech, sexual content, self-harm, violence)
- Secure logging with automatic PII redaction before log output
- Rate limiting per endpoint with customizable limits
- Security headers (X-Frame-Options, X-Content-Type-Options, X-XSS-Protection, CSP)
- Row-Level Security (RLS) preparation for multi-tenant deployments
- Data retention policies and GDPR compliance features
- Production deployment security checklist
- Incident response playbooks
- Comprehensive security testing guide
- 45+ security tests with 85% coverage
- Updated documentation: [Security Guide](docs/Security.md)

### Added (S7 - Frontend Chat UI)
- React + TypeScript chat interface with modern, responsive design
- Message list component with user/assistant message differentiation
- RAG toggle to enable/disable document retrieval
- Web Search toggle to enable/disable search tool
- Document ingestion UI for uploading PDFs and text files
- Citation display for RAG-retrieved sources
- LangSmith trace link display (when available)
- Session management with persistent session IDs
- Real-time streaming support (SSE)
- Loading states and error handling
- Accessibility features (ARIA labels, keyboard navigation)
- Dark mode support
- 35 comprehensive frontend tests with Vitest and React Testing Library
- Updated documentation: Frontend usage in [Setup Guide](docs/Setup.md)

### Added (S6 - Observability with LangSmith)
- LangSmith integration for distributed tracing
- Root trace creation for each chat request
- Span hierarchy: Request → Memory → RAG → Tool → LLM
- Cost tracking with token usage and model pricing
- Latency measurement for all operations
- Metadata tagging (model, provider, environment, session_id)
- Trace URL generation and frontend display
- Sampling configuration for production (10% default)
- Error span capture with exception details
- Configuration via environment variables (`LANGSMITH_API_KEY`, `LANGSMITH_PROJECT`, `LANGSMITH_TRACING`)
- 15 observability tests
- Updated documentation: [Observability Guide](docs/Observability.md)

### Added (S5 - MCP-Style Web Search Tool)
- Tool contract with name, description, input/output schemas, max_runtime
- Web search integration with DuckDuckGo (free) and SerpAPI (premium) providers
- Domain blocklist for filtering unsafe/unwanted websites
- Input sanitization to prevent injection attacks
- Output normalization (title, snippet, url, published_at)
- Rate limiting (5 requests per minute per session)
- Timeout handling (5 seconds default, configurable)
- Error handling with graceful fallbacks
- Tool usage logging and observability integration
- Configuration via environment variables (`WEB_SEARCH_ENABLED`, `WEB_SEARCH_PROVIDER`, `WEB_SEARCH_TIMEOUT_MS`)
- 25 tool-related tests with 80% coverage
- Updated documentation: [Tools Guide](docs/Tools.md)

### Added (S4 - RAG with Vector Search)
- Document ingestion pipeline for PDF, text, and URL sources
- Token-aware text splitting with configurable chunk size (512 tokens default) and overlap (50 tokens default)
- OpenAI embedding generation (`text-embedding-3-small`, 1536 dimensions)
- PostgreSQL + pgvector vector database with cosine similarity search
- Top-k retrieval with configurable similarity threshold
- MMR (Maximal Marginal Relevance) for diversity in retrieved results
- Document deduplication via SHA256 checksums
- Citation formatting with source attribution
- Document and chunk database models with CASCADE deletion
- IVFFlat vector index for performance optimization
- RAG API endpoints: `/rag/ingest`, `/rag/ingest/url`, `/rag/ingest/text`, `/rag/search`, `/rag/documents`
- Chat API integration with `use_rag` flag
- Configuration via environment variables (`RAG_ENABLED`, `RAG_TOP_K`, `RAG_CHUNK_SIZE`, `RAG_CHUNK_OVERLAP`)
- 40 RAG tests with 75% coverage
- Updated documentation: [Memory & RAG Guide](docs/Memory-RAG.md), [RAG Guide](docs/RAG.md)

### Added (S3 - Short-Term Memory)
- PostgreSQL-backed conversation memory with session isolation
- Database models: `Session` and `Message` with foreign key constraints
- Memory store with windowing by token count and turn limit
- Alembic migrations for database schema management
- Session management: `get_or_create_session()` with atomic upsert
- Message storage: `add_message()` and `get_messages()` with windowing
- Comprehensive input validation (session_id: 1-255 chars, content: 1B-1MB)
- Race condition prevention using PostgreSQL `ON CONFLICT` clause
- CASCADE delete for orphaned message prevention
- Session ownership validation: `validate_session_access()`
- Database connection pooling and lifecycle management
- Memory configuration: `MEMORY_MAX_TOKENS`, `MEMORY_MAX_TURNS`, `DATABASE_URL`
- Token counting with tiktoken integration
- Composite indexes for query optimization
- 59 comprehensive tests for memory system (65% coverage)
- Updated documentation: [Memory & RAG Guide](docs/Memory-RAG.md)

### Added (S2 - Chat API)
- `/chat` endpoint with POST support for chat interactions
- ChatRequest/ChatResponse schemas with validation
- Session-aware chat with conversation history
- Streaming response support (SSE)
- Rate limiting: 10 requests per 60 seconds per IP
- Usage tracking: prompt_tokens, completion_tokens, latency_ms
- Error handling for provider and database failures
- 21 comprehensive tests for chat API (82% coverage)

### Added (S1 - Provider Adapter)
- Abstract `LLMProvider` interface with `generate()` and `generate_stream()` methods
- OpenAI provider implementation with retry logic and error handling
- Provider factory (`get_provider()`) for swappable provider configuration
- Comprehensive error hierarchy: `ProviderError`, `ProviderAPIError`, `ProviderAuthError`, `ProviderRateLimitError`, `ProviderTimeoutError`, `ProviderConfigError`
- LLM configuration in settings: `LLM_PROVIDER`, `LLM_MODEL`, `LLM_TEMPERATURE`, `LLM_TIMEOUT`, `LLM_MAX_RETRIES`, `LLM_MAX_TOKENS`
- Exponential backoff retry logic using tenacity (configurable, default: 3 attempts)
- Token usage tracking in `LLMResponse`
- Streaming support for real-time completions
- 35 comprehensive tests for provider system (94% code coverage)
- Updated documentation: [Providers Guide](docs/Providers.md), [Setup Guide](docs/Setup.md)

### Security Fixes
- Fixed race condition in session creation (critical)
- Added comprehensive input validation (critical)
- Implemented session ownership validation (critical)
- Fixed N+1 query performance issue (high)
- Added proper error handling with logging (high)
- Added settings validation with Pydantic validators (medium)
- Prevented database URL logging exposure (medium)
- Fixed memory leak in database connection cleanup (medium)
- Added foreign key constraints with CASCADE (high)

### Dependencies
- Added `asyncpg>=0.29.0,<1.0` - PostgreSQL async driver
- Added `sqlalchemy[asyncio]>=2.0.0,<3.0` - ORM with async support
- Added `alembic>=1.13.0,<2.0` - Database migration tool
- Added `tiktoken>=0.8.0,<1.0` - Token counting library
- Added `openai>=1.54.0,<2.0` - OpenAI Python SDK
- Added `tenacity>=8.2.0,<9.0` - Retry library with exponential backoff
- Added `pgvector>=0.2.0,<1.0` - PostgreSQL vector extension
- Added `pypdf>=3.0.0,<4.0` - PDF parsing library
- Added `beautifulsoup4>=4.12.0,<5.0` - HTML parsing for web scraping
- Added `langsmith>=0.1.0,<1.0` - LangSmith SDK for observability
- Added `duckduckgo-search>=4.0.0,<5.0` - DuckDuckGo search integration

### Changed
- Updated feature status indicators in README (all S0-S9 complete)
- Enhanced error messages with more context
- Improved logging format with structured fields
- Optimized database queries with composite indexes

### Fixed
- Fixed race condition in session creation (critical)
- Added comprehensive input validation (critical)
- Implemented session ownership validation (critical)
- Fixed N+1 query performance issue (high)
- Added proper error handling with logging (high)
- Added settings validation with Pydantic validators (medium)
- Prevented database URL logging exposure (medium)
- Fixed memory leak in database connection cleanup (medium)
- Added foreign key constraints with CASCADE (high)

### Security
- Implemented PII redaction before logging
- Added input moderation for harmful content
- Enabled rate limiting on all API endpoints
- Added security headers (X-Frame-Options, CSP, etc.)
- Implemented RLS preparation for multi-tenant scenarios
- Added data retention policies for GDPR compliance

---

## [0.0.1] - 2025-01-06

### Added
- Initial repository scaffolding (S0)
- FastAPI backend with `/status` endpoint
- React + TypeScript frontend
- Docker Compose development stack
- Pre-commit hooks (ruff for Python, eslint for TypeScript)
- CORS configuration
- Basic test suite with pytest and vitest
- CI pipeline with lint, test, and build jobs
- README with quickstart instructions
- MIT License
