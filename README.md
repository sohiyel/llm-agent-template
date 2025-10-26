# LLM Agent Template

A reusable, full-stack starter kit for building LLM-powered agents. It pairs a Python backend with swappable LLM providers, a React + TypeScript frontend, minimal RAG tooling, and monitoring via LangSmith. The project is scaffolded according to the product requirements document in [PRD.md](PRD.md).

## Features

✅ **Swappable LLM Providers** - Abstract provider interface with OpenAI implementation (S1)
✅ **Chat API** - RESTful endpoints for chat interactions with streaming support (S2)
✅ **Short-Term Memory** - PostgreSQL-backed conversation memory with session isolation (S3)
✅ **RAG** - Retrieval-augmented generation with vector search (S4)
✅ **Agent Orchestration** - Multi-step reasoning and tool use with web search (S5)
✅ **Observability** - LangSmith integration for tracing and monitoring (S6)
✅ **Frontend Chat UI** - React + TypeScript chat interface with RAG and tool toggles (S7)
✅ **Security Hardening** - PII redaction, input moderation, rate limiting, Row-Level Security (RLS), and secure logging (S8)
✅ **Documentation** - Comprehensive guides for setup, deployment, security, and evaluation (S9)

## Prerequisites

- **Python** 3.11 or higher
- **Node.js** 20 or higher
- **Docker** and Docker Compose
- **Git**

## Quickstart

```bash
# 1. Clone and setup
git clone <repository-url>
cd llm-agent-template
make setup   # Install dependencies and set up pre-commit hooks

# 2. Configure environment (optional for development)
cp .env.example .env
# Edit .env with your API keys if needed

# 3. Start the stack
make dev     # Launch backend, frontend, and databases

# 4. Access the application
# - Frontend: http://localhost:5173
# - Backend API: http://localhost:8001
# - API Docs: http://localhost:8001/docs

# 5. Run tests and linting
make test    # Run all tests
make lint    # Run all linters
```

For detailed instructions, see [docs/Setup.md](docs/Setup.md).

## Architecture

The LLM Agent Template follows a modular architecture with clear separation of concerns:

```
┌─────────────────────────────────────────────────────────────────────────┐
│                         Frontend (React + TS)                           │
│                    http://localhost:5173                                │
│   ┌──────────────┐  ┌──────────────┐  ┌──────────────┐                │
│   │  Chat UI     │  │  RAG Toggle  │  │  Tool Toggle │                │
│   └──────────────┘  └──────────────┘  └──────────────┘                │
└─────────────────────────────────────────────────────────────────────────┘
                                 │
                                 ▼ HTTP/JSON
┌─────────────────────────────────────────────────────────────────────────┐
│                      Backend API (FastAPI)                              │
│                    http://localhost:8001                                │
│   ┌──────────────────────────────────────────────────────────────────┐ │
│   │  /chat      /status      /memory      /rag/ingest               │ │
│   └──────────────────────────────────────────────────────────────────┘ │
└─────────────────────────────────────────────────────────────────────────┘
                                 │
                 ┌───────────────┼───────────────┐
                 ▼               ▼               ▼
        ┌────────────────┐  ┌────────┐  ┌──────────────┐
        │  Orchestrator  │  │ Memory │  │ Observability│
        │                │  │ Store  │  │  (LangSmith) │
        └────────────────┘  └────────┘  └──────────────┘
                 │               │
     ┌───────────┼───────────┐   │
     ▼           ▼           ▼   ▼
┌─────────┐ ┌────────┐ ┌──────────────┐
│   LLM   │ │  RAG   │ │    Tools     │
│Provider │ │ (Vector│ │ (Web Search) │
│(OpenAI) │ │ Search)│ │              │
└─────────┘ └────────┘ └──────────────┘
                 │
                 ▼
      ┌──────────────────┐
      │   PostgreSQL     │
      │   + pgvector     │
      └──────────────────┘
```

### Request Flow

1. **User Input** → Frontend sends message to `/chat` endpoint
2. **API Layer** → Validates request, applies rate limiting and security checks
3. **Memory Read** → Retrieves conversation history from PostgreSQL
4. **RAG (Optional)** → Retrieves relevant documents using vector search
5. **Tools (Optional)** → Executes web search if needed
6. **LLM Call** → Sends prompt with context to OpenAI (or other provider)
7. **Memory Write** → Stores assistant response in database
8. **Observability** → Logs traces, costs, and latency to LangSmith
9. **Response** → Returns formatted response to frontend

## Repository Layout

```
llm-agent-template/
├── backend/                 # Python backend
│   ├── api/                 # FastAPI endpoints (/chat, /status, /memory, /rag)
│   ├── orchestrator/        # Main orchestration logic
│   ├── providers/           # LLM provider adapters (OpenAI, swappable)
│   ├── memory/              # Conversation memory (PostgreSQL)
│   ├── rag/                 # RAG ingestion and retrieval (pgvector)
│   ├── tools/               # Web search tool (MCP-style)
│   ├── observability/       # LangSmith tracing
│   ├── security/            # PII redaction, moderation, rate limiting
│   ├── config/              # Settings and configuration
│   └── tests/               # Unit and integration tests
├── frontend/                # React + TypeScript frontend
│   ├── src/
│   │   ├── components/      # Chat UI, citation panel, toggles
│   │   ├── pages/           # Main app page
│   │   └── lib/             # API client, hooks
│   └── tests/               # Component and integration tests
├── infra/                   # Infrastructure
│   ├── docker/              # Dockerfiles (backend, frontend)
│   └── compose/             # docker-compose configurations
├── docs/                    # Documentation
│   ├── Setup.md             # Detailed setup instructions
│   ├── Providers.md         # How to swap LLM providers
│   ├── Memory-RAG.md        # Memory and RAG design
│   ├── Tools.md             # Web search tool documentation
│   ├── Observability.md     # LangSmith monitoring
│   ├── Deploy.md            # Deployment guide
│   ├── Security.md          # Security features and best practices
│   └── Evaluation.md        # Evaluation and testing guide
├── .github/workflows/       # CI/CD pipelines
├── Makefile                 # Development commands
├── PRD.md                   # Product requirements document
├── CHANGELOG.md             # Version history
├── CONTRIBUTING.md          # Contribution guidelines
└── LICENSE                  # MIT License
```

## Configuration

The application is configured via environment variables. Create a `.env` file from `.env.example`:

```bash
cp .env.example .env
```

### Core Configuration

| Variable | Description | Default | Required |
|----------|-------------|---------|----------|
| `ENVIRONMENT` | Environment mode | `development` | No |
| `DATABASE_URL` | PostgreSQL connection URL | `postgresql://postgres:postgres@localhost:5432/agent` | Yes |
| `VECTOR_DATABASE_URL` | Vector database URL | `postgresql://postgres:postgres@localhost:6432/vector` | Yes (for RAG) |

### LLM Provider Configuration

| Variable | Description | Default | Required |
|----------|-------------|---------|----------|
| `OPENAI_API_KEY` | OpenAI API key | - | Yes (production) |
| `LLM_PROVIDER` | Provider to use | `openai` | No |
| `LLM_MODEL` | Model name | `gpt-4o-mini` | No |
| `LLM_TEMPERATURE` | Sampling temperature (0-2) | `0.7` | No |
| `LLM_TIMEOUT` | Request timeout (seconds) | `30` | No |
| `LLM_MAX_RETRIES` | Number of retry attempts | `3` | No |
| `LLM_MAX_TOKENS` | Max tokens in response | - | No |

### Memory Configuration

| Variable | Description | Default | Required |
|----------|-------------|---------|----------|
| `MEMORY_MAX_TOKENS` | Max tokens in conversation window | `4000` | No |
| `MEMORY_MAX_TURNS` | Max turns to keep in memory | `20` | No |

### RAG Configuration

| Variable | Description | Default | Required |
|----------|-------------|---------|----------|
| `RAG_ENABLED` | Enable RAG features | `true` | No |
| `RAG_TOP_K` | Number of results to retrieve | `5` | No |
| `RAG_CHUNK_SIZE` | Document chunk size | `512` | No |
| `RAG_CHUNK_OVERLAP` | Chunk overlap | `50` | No |

### Tool Configuration

| Variable | Description | Default | Required |
|----------|-------------|---------|----------|
| `WEB_SEARCH_ENABLED` | Enable web search tool | `true` | No |
| `WEB_SEARCH_PROVIDER` | Search provider | `duckduckgo` | No |
| `WEB_SEARCH_MAX_RESULTS` | Max search results | `5` | No |
| `WEB_SEARCH_TIMEOUT_MS` | Search timeout | `5000` | No |
| `SERPAPI_API_KEY` | SerpAPI key (if using SerpAPI) | - | No |

### Security Configuration

| Variable | Description | Default | Required |
|----------|-------------|---------|----------|
| `SECURITY_PII_REDACTION_ENABLED` | Enable PII redaction | `true` | No |
| `SECURITY_INPUT_MODERATION_ENABLED` | Enable input moderation | `true` | No |
| `RATE_LIMIT_ENABLED` | Enable rate limiting | `true` | No |
| `RATE_LIMIT_REQUESTS` | Requests per period | `10` | No |
| `RATE_LIMIT_PERIOD` | Period in seconds | `60` | No |

### Observability Configuration

| Variable | Description | Default | Required |
|----------|-------------|---------|----------|
| `LANGSMITH_API_KEY` | LangSmith API key | - | No |
| `LANGSMITH_PROJECT` | LangSmith project name | `llm-agent-template` | No |
| `LANGSMITH_TRACING` | Enable tracing | `true` | No |

For complete configuration details, see [docs/Setup.md](docs/Setup.md).

## Troubleshooting

### Common Issues

#### Backend Won't Start

**Symptom**: Backend container exits immediately or shows connection errors

**Solutions**:
```bash
# Check if port 8000/8001 is already in use
lsof -i :8001

# Verify database is running
docker compose ps db

# Check backend logs
docker compose logs backend

# Ensure .env file exists
cp .env.example .env
```

#### Frontend Can't Connect to Backend

**Symptom**: CORS errors or 404s in browser console

**Solutions**:
```bash
# Verify backend is running
curl http://localhost:8001/status

# Check CORS configuration
# Ensure CORS_ORIGINS includes http://localhost:5173

# Restart services
docker compose restart backend frontend
```

#### Database Connection Errors

**Symptom**: `ConnectionRefusedError` or `OperationalError`

**Solutions**:
```bash
# Check database is running
docker compose ps db

# Test database connection
docker exec -it db psql -U postgres -d agent -c "SELECT 1"

# Check DATABASE_URL format
echo $DATABASE_URL

# Restart database
docker compose restart db
```

#### Tests Failing

**Symptom**: pytest or vitest errors

**Solutions**:
```bash
# Ensure dependencies are installed
make setup

# Run tests with verbose output
make test

# Run specific test suite
make test:backend  # Backend only
make test:frontend # Frontend only

# Check pre-commit hooks
pre-commit run --all-files
```

#### Docker Build Failures

**Symptom**: Docker build errors

**Solutions**:
```bash
# Clear Docker cache
docker builder prune -a

# Rebuild without cache
docker compose build --no-cache

# Check disk space
df -h
```

#### LangSmith Traces Not Appearing

**Symptom**: No traces in LangSmith dashboard

**Solutions**:
```bash
# Verify LANGSMITH_API_KEY is set
echo $LANGSMITH_API_KEY

# Check LANGSMITH_TRACING is enabled
echo $LANGSMITH_TRACING

# Check backend logs for trace errors
docker compose logs backend | grep langsmith

# Verify project name
echo $LANGSMITH_PROJECT
```

For more detailed troubleshooting, see:
- [docs/Setup.md](docs/Setup.md#troubleshooting) - Setup issues
- [docs/Deploy.md](docs/Deploy.md#troubleshooting) - Deployment issues
- [docs/Security.md](docs/Security.md) - Security configuration issues

## Documentation

Comprehensive guides are available in the `/docs` directory:

### Getting Started
- **[Setup.md](docs/Setup.md)** - Detailed installation and configuration
- **[API-Testing.md](docs/API-Testing.md)** - Manual API testing with curl

### Architecture & Features
- **[Providers.md](docs/Providers.md)** - How to swap LLM providers
- **[Memory-RAG.md](docs/Memory-RAG.md)** - Memory and RAG architecture
- **[Tools.md](docs/Tools.md)** - Web search tool documentation
- **[Observability.md](docs/Observability.md)** - LangSmith monitoring setup

### Deployment & Security
- **[Deploy.md](docs/Deploy.md)** - Production deployment guide
- **[Security.md](docs/Security.md)** - Security features and best practices
- **[RLS.md](docs/RLS.md)** - Row-Level Security for multi-tenancy

### Development
- **[Evaluation.md](docs/Evaluation.md)** - Testing and evaluation framework
- **[PORTFOLIO_GUIDE.md](docs/PORTFOLIO_GUIDE.md)** - �� **Complete guide to enhance this project for your portfolio**
- **[IMPLEMENTATION_CHECKLIST.md](docs/IMPLEMENTATION_CHECKLIST.md)** - ✅ **Step-by-step checklist for portfolio features**

## Contributing

1. Fork the repository and branch from `main`.
2. Keep commits small and meaningful; follow Conventional Commits.
3. Ensure `make lint`, `make test`, and `make build` pass before opening a PR.
4. Run `pre-commit` locally to catch formatting issues early.
5. Request a review; CI must be green prior to merging.

## License

This project is licensed under the MIT License. See `LICENSE` for details.
