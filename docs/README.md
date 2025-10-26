# Project Documentation

This directory contains detailed guides for setup, configuration, operations, and portfolio development.

## 🚀 Portfolio Enhancement Guides (NEW!)

**Transform this project into a portfolio showcase**

- **[ROADMAP.md](ROADMAP.md)** - 📍 **START HERE** - Visual roadmap with 3-week plan
- **[QUICK_START_PORTFOLIO.md](QUICK_START_PORTFOLIO.md)** - ⚡ Weekend warrior guide (20 hours)
- **[PORTFOLIO_GUIDE.md](PORTFOLIO_GUIDE.md)** - 📚 Comprehensive 7-phase guide (40+ pages)
- **[PORTFOLIO_SUMMARY.md](PORTFOLIO_SUMMARY.md)** - 📊 Impact vs effort matrix & quick reference
- **[IMPLEMENTATION_CHECKLIST.md](IMPLEMENTATION_CHECKLIST.md)** - ✅ Detailed task checklist

## Available Documentation

### Setup & Configuration
- **[Setup.md](Setup.md)** - Development environment setup and installation
- **[Providers.md](Providers.md)** - LLM provider configuration and swapping
- **[Deploy.md](Deploy.md)** - Deployment guide

### Features & Implementation
- **[Memory-RAG.md](Memory-RAG.md)** - Short-term memory and RAG implementation
- **[RAG.md](RAG.md)** - Retrieval-augmented generation details
- **[Tools.md](Tools.md)** - Agent tools and capabilities
- **[Observability.md](Observability.md)** - LangSmith integration and monitoring

### Security & Testing
- **[Security.md](Security.md)** - Security implementation and best practices
- **[SECURITY.md](SECURITY.md)** - Security policy and guidelines
- **[SECURITY_TESTING.md](SECURITY_TESTING.md)** - Security testing procedures
- **[API_TESTING.md](API_TESTING.md)** - Manual API testing guide with curl examples

### Development & Operations
- **[Evaluation.md](Evaluation.md)** - Evaluation suite
- **[DATABASE_OPERATIONS.md](DATABASE_OPERATIONS.md)** - Database operations guide
- **[RLS.md](RLS.md)** - Row-Level Security for multi-tenancy

## Quick Commands

```bash
make setup   # Install dependencies and set up pre-commit hooks
make dev     # Launch the local stack via Docker Compose
make test    # Run all tests (backend and frontend)
make lint    # Run linters (ruff for backend, ESLint for frontend)
make build   # Build backend Docker image and frontend assets
make docs    # List available documentation files
make ci      # Run full CI pipeline (lint, test, build)
```

For more commands, run `make help` or see the [Makefile](../Makefile).
