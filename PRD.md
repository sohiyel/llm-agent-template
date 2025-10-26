# LLM-Agent-Template — Product Requirements Document (PRD)

**Owner:** You
**Date:** 06 Oct 2025
**Version:** 2.1 (General Template with Concrete Choices)

---

## 1) Overview

**Goal:** Provide a *simple, general-purpose* LLM agent starter that you can reuse across projects. No prebuilt roles or domain assumptions. Clean abstractions for the model, memory, RAG, a minimal MCP-style web search tool, observability with LangSmith, and a tiny React+TypeScript front-end. The stack is containerized and documented, with a Makefile to standardize common tasks.

---

## 2) Explicit Choices (from requirements)

* **Base stack:** Python backend + React TypeScript frontend.
* **LLM provider:** OpenAI by default, *replaceable via a provider adapter*.
* **Secrets:** API keys in `.env` (never committed).
* **Memory:** Simple short-term context + optional long-term store backed by DB.
* **RAG:** Minimal ingestion + retrieval (pgvector on Supabase or local vector DB).
* **MCP-like tool:** A simple, sandboxed **Web Search** tool exposed via a tool interface.
* **Monitoring:** LangSmith traces + cost/latency metrics.
* **Dockerization:** Backend & Frontend containerized; dev and prod profiles.
* **Documentation:** Clear setup, config, and runbooks.
* **Makefile:** Common developer workflows (build, run, test, lint, eval, docs).

---

## 3) Success Criteria

* **Replaceability:** Swap OpenAI for another provider by editing provider adapter only.
* **Simplicity:** New project can be bootstrapped in <30 minutes.
* **Reliability:** Clear error handling; tool and RAG calls have timeouts and fallbacks.
* **Observability:** Every request is traced; basic dashboards for latency & cost.
* **Docs & DX:** One readme to set up everything; Makefile covers the happy-path flows.

---

## 4) High-Level Architecture

**Modules:**

1. **Frontend (React+TS):** Minimal chat UI; environment points to backend; shows traces link (if available).
2. **API Layer (Python):** `/chat`, `/status`, `/memory`, `/rag` endpoints; simple auth hook (optional).
3. **Orchestrator:** Assembles prompts, calls LLM, optionally hits tools/RAG, writes memory, emits telemetry.
4. **Provider Adapter:** OpenAI default; interface allows drop-in replacements (Anthropic, local models).
5. **Memory:** Short-term window (in DB) + optional long-term facts/summaries.
6. **RAG:** Ingestion → embeddings → pgvector index → hybrid retrieval → citation packaging.
7. **Tooling (MCP-like):** Web Search tool with strict schema, timeouts, and output sanitization.
8. **Observability:** LangSmith traces (routerless) at request/LLM/tool/RAG spans.
9. **Storage:** Supabase (Postgres/pgvector/object storage) or local containers for dev.
10. **Config:** `.env` values validated at boot; feature flags for RAG/tool on/off.
11. **Docker:** Separate images for backend/frontend; docker-compose for local dev.

**Request Flow:**
Frontend → Backend `/chat` → Memory read (short+long) → (optional) RAG retrieval → (optional) Web Search tool → Provider call (OpenAI adapter) → Memory write → Response → LangSmith trace persisted.

---

## 5) Data Model (Conceptual)

* **User**: id, created_at, flags.
* **Session**: id, user_id, started_at, last_active, settings (streaming, RAG on/off).
* **Message**: id, session_id, role {system|user|assistant|tool}, content, token_in/out, cost_estimate, timestamps.
* **Memory**: id, user_id, type {short|long}, payload (text/JSON), created_at, tags.
* **Document**: id, owner (user/tenant), metadata, storage_uri, checksum.
* **Chunk**: id, document_id, text, embedding, span_idx.
* **TraceRef**: id, session_id, langsmith_run_id, created_at.

---

## 6) Functional Requirements

1. **LLM Provider Abstraction**

   * Single interface: `generate(prompt, options) -> output`.
   * Retry/backoff; streaming optional; structured error surface.
   * Config selects model/provider; per-request overrides allowed.

2. **Prompt Assembly**

   * Minimal system prompt + conversation window + (optional) retrieved contexts.
   * Prompt templates versioned; configuration toggles for verbosity/citations.

3. **Memory (Simple)**

   * Short-term: bounded window by tokens/turns with rolling summarization.
   * Long-term (optional): salient facts or user notes stored explicitly.
   * Read policy: similarity + recency; Write policy: salience/consent basics.

4. **RAG (Minimal)**

   * Ingestion endpoints (file/URL).
   * Splitter → embed → pgvector upsert.
   * Retrieval: top‑k + MMR; return source titles/URIs for citation.
   * Toggle RAG on/off per request or session.

5. **MCP-like Web Search Tool**

   * Tool contract with `name, description, input_schema, output_schema, max_runtime_ms`.
   * Input sanitization; rate-limit; timeout with graceful abort.
   * Output normalization: title, snippet, url, published_at when available.
   * Guardrails: blocklisted domains list; user-agent and robots compliance.

6. **Observability (LangSmith)**

   * One root trace per request; spans for memory read/write, RAG, and tool calls.
   * Attach cost/latency; tag with model, provider, and env.
   * Error spans with reasons; sampling config for noisy paths.

7. **API**

   * `POST /chat`: input text, flags (RAG/tool on/off), session id.
   * `GET /status`: health, versions.
   * `GET/POST /memory`: list/add/delete long-term entries.
   * `POST /rag/ingest`: file/URL ingestion; returns doc id.
   * `GET /rag/search`: developer test endpoint (optional).

8. **Frontend (React+TS)**

   * Minimal chat surface; toggles for RAG and Web Search; displays citations.
   * Shows trace link (LangSmith) if available; basic session management.

9. **Config & Secrets**

   * `.env` for secrets (OpenAI, Supabase, LangSmith).
   * Validation at boot; required/optional keys clearly documented.
   * Non-secret config in `config.json` or env.

10. **Dockerization**

* Backend and Frontend Dockerfiles.
* `docker-compose.yml` for local dev with DB/vector service.
* Profiles: `dev` (hot reload, mocks) and `prod` (optimized).
* Healthchecks; log drivers; resource limits.

11. **Documentation**

* Top-level README: quickstart, architecture, configuration, troubleshooting.
* `/docs` with how-tos: memory, RAG, tool, provider swap, LangSmith, deployment.
* Diagrams of request flow and data lifecycle.

12. **Makefile**

* Standardized tasks for local dev and CI. (See section 10.)

---

## 7) Non-Functional Requirements

* **Latency Targets:** p95 ≤ 3.5s non-RAG; ≤ 6.0s RAG/tool (model/provider dependent).
* **Safety:** Input/output moderation hooks (extensible); domain deny-list for search.
* **Security:** RLS for multi-tenant DBs; redact PII in logs; encrypted storage.
* **Scalability:** Stateless API; horizontal scale; background workers for ingestion.
* **Portability:** Provider-agnostic adapter; embedders swappable (OpenAI vs BGE-M3).
* **Testability:** Integration tests for memory/RAG/tool; golden datasets for eval.

---

## 8) Step-by-Step Implementation Guide (Branch-by-Branch Plan — No Code)

> Each step is executed on a **new short‑lived branch**, fully tested, reviewed, and merged to `main` before starting the next. CI gates merges (Lint → Test → Build). Use Conventional Commits for traceability.

### S0 — Repo Init & CI Skeleton

**Branch:** `feat/s0-repo-init`
**Scope:** Repo structure, Makefile targets (stubs OK), base docs, Dockerfiles, docker‑compose, `.env.example`, CI pipeline with placeholder jobs, commit hooks.
**Tests:** Smoke tests proving CI runs; “hello world” unit tests for backend & frontend.
**Definition of Done (DoD):** CI green (lint/test/build); repo boots with `make dev`; README quickstart works.

### S1 — Provider Adapter (OpenAI default, swappable)

**Branch:** `feat/s1-provider-adapter`
**Scope:** Provider interface + OpenAI implementation; config from `.env`; retries/backoff; error surface.
**Tests:** Unit tests: adapter happy/timeout/error; contract tests with a mock provider.
**DoD:** Swap provider in config without touching orchestrator; coverage ≥80% for adapter.

### S2 — API Surface (chat & status)

**Branch:** `feat/s2-api`
**Scope:** `POST /chat`, `GET /status`; request/response schemas; input validation; basic orchestrator stub.
**Tests:** Unit tests for validators; integration test calling `/chat` (mock model).
**DoD:** CI green; latency budget noted; error messages consistent.

### S3 — Memory (Short‑Term)

**Branch:** `feat/s3-memory-short`
**Scope:** Windowed conversation memory with token/turn caps; rolling summarization.
**Tests:** Unit tests for windowing & summarizer; integration test: two consecutive `/chat` calls reuse context.
**DoD:** Memory read/write spans visible in traces (mock LangSmith ok).

### S4 — RAG (Minimal)

**Branch:** `feat/s4-rag-minimal`
**Scope:** Ingestion endpoint(s) for URL/file; splitter; embeddings; pgvector index; retrieval API used by orchestrator when flag is on; citation packaging.
**Tests:** Unit tests for splitter/metadata; integration test: ingest → retrieve → `/chat` includes citations; deterministic small corpus fixture.
**DoD:** Toggle RAG on/off per request/session; sources included in responses.

### S5 — MCP‑Style Web Search Tool

**Branch:** `feat/s5-tool-websearch`
**Scope:** Tool contract (name/desc/input/output schemas, max runtime); web search client; allow/deny lists; timeouts; sanitization; rate limits.
**Tests:** Unit tests for schema validation and timeout; injection red‑team cases; integration test path via `/chat`.
**DoD:** Tool usage appears in traces; blocked domains truly blocked; graceful failure path.

### S6 — Observability (LangSmith)

**Branch:** `feat/s6-observability-langsmith`
**Scope:** Root trace + spans for provider call, memory, RAG, tool; cost and latency tags; run links returned to frontend (optional).
**Tests:** Unit tests mocking client; assert spans and metadata; integration test ensures a run id exists.
**DoD:** Dashboard charts show latency/cost; sampling documented.

### S7 — Frontend (React + TS)

**Branch:** `feat/s7-frontend-chat`
**Scope:** Minimal chat UI; toggles (RAG on/off, Web Search on/off); citation rendering; LangSmith link (if provided).
**Tests:** Component tests for UX states; TS typecheck; a11y basic checks.
**DoD:** Works against local backend via `make dev`; e2e smoke (headless) optional.

### S8 — Security & Hardening

**Branch:** `feat/s8-security-hardening`
**Scope:** PII redaction before logging; input moderation hooks; rate limiting on `/chat`; RLS review for DB.
**Tests:** Unit tests for redaction; integration test ensures logs are clean; load‑lite sanity.
**DoD:** Security review notes captured; configs documented.

### S9 — Documentation & Release

**Branch:** `feat/s9-docs-release`
**Scope:** Complete `/docs` set (Setup, Providers, Memory‑RAG, Tools, Observability, Deploy, Security, Evaluation notes); update README diagrams; version bump; CHANGELOG.
**Tests:** Docs linter (links/anchors); README quickstart CI job.
**DoD:** Tag `v0.1.0`; branch protections enforced; contributor guide merged.

**Branch Protection Rules (applies to all PRs):**

* Require status checks: **Lint**, **Test**, **Build** to pass.
* Require at least 1 code review.
* Disallow force‑pushes to `main`; require branches to be up‑to‑date with `main` before merge.
* (Optional) Require Conventional Commits for merge via status check.

---

## 9) RAG & Memory Policies (Minimal Defaults) (Minimal Defaults)

* **Write:** Only store long-term when the user explicitly asks or when salient facts are repeated.
* **Read:** Retrieve top‑k long-term items by similarity + recency; cap tokens.
* **Ingestion:** Accept PDFs/URLs; dedupe by checksum; re-embed when embedder changes.
* **Retrieval:** Top‑k with MMR; include source titles/URIs; never fabricate citations.

---

## 10) Makefile Plan (Targets & What They Do — no commands)

* `make setup` — Create local env files, install dependencies, pre-commit hooks.
* `make dev` — Run backend & frontend in dev mode (hot reload) + local DB/vector.
* `make test` — Run all tests for backend and frontend.
* `make test:backend` — Backend tests only (unit + integration).
* `make test:frontend` — Frontend tests only (unit + component).
* `make lint` — Run linters/formatters for backend & frontend.
* `make lint:backend` — Backend lint/format (static analysis + formatting checks).
* `make lint:frontend` — Frontend lint/format.
* `make build` — Build Docker images for backend and frontend.
* `make up` — `docker-compose` up with the full stack (detached).
* `make down` — Stop and remove containers/volumes as appropriate.
* `make migrate` — Apply DB migrations/seed data.
* `make eval` — Execute the evaluation suite and print a summary.
* `make docs` — Build or refresh documentation site/pages.
* `make clean` — Remove caches, temp files, build artifacts.
* `make release` — Tag and package a release (version bump, changelog update).
* `make ci` — Composite target that runs lint → test → build in CI environments.

---

## 11) Documentation Plan (What to Include) (What to Include)

* **README (root):** Quickstart, prerequisites, one-command dev run, architecture diagram, configuration table (env vars), troubleshooting.
* **/docs/Setup.md:** Detailed install (backend/frontend), secret management, local vs production.
* **/docs/Providers.md:** How to swap OpenAI for another provider (adapter steps, config keys, test checklist).
* **/docs/Memory-RAG.md:** How the memory and RAG work, ingestion tips, citation rules.
* **/docs/Tools.md:** Tool contract, the Web Search tool policies, rate limits, domain allow/deny lists.
* **/docs/Observability.md:** LangSmith setup, trace taxonomy, dashboards, alerts.
* **/docs/Deploy.md:** Docker/compose profiles, environment matrix, backup/restore.
* **/docs/Security.md:** PII redaction, RLS, data retention, incident playbooks.
* **/docs/Evaluation.md:** Datasets, rubrics, CI gating, interpreting results.

---

## 12) Acceptance Criteria

* Configure `.env`, run `make dev`, open the frontend, and complete a full request round-trip with:
  a) OpenAI response only,
  b) OpenAI + Memory,
  c) OpenAI + Memory + RAG retrieval,
  d) OpenAI + Web Search tool (MCP-like).
* Swap provider by changing only adapter config + provider keys; all tests still pass.
* LangSmith shows traces with spans for LLM, memory, RAG, and tool calls.
* Docker build & compose work in a clean environment without manual tweaks.

---

## 13) Risks & Mitigations

* **Provider lock-in:** Strict adapter interface; tests for provider swap.
* **Search tool injection:** Input sanitization, deny-list, strict output schema; timeouts.
* **Cost creep:** Token budgets, retrieval caps, tool call limits; LangSmith cost tags.
* **Data leakage:** PII redaction before logs; least-privilege DB roles; RLS.
* **Latency spikes:** Cache embeddings; prewarm vector indexes; async ingestion.

---

## 14) Linting & Formatting Policy (No-Code Spec)

**Backend (Python):**

* Static analysis + style: choose a linter that covers import order, unused code, docstring presence, and common pitfalls.
* Formatting: auto-formatter with 88–120 line length (decide and document); consistent string quotes; trailing commas where beneficial.
* Type checks (optional, recommended): gradual typing policy with fail-on-new violations in CI.
* Pre-commit hooks: run formatter, linter, and basic security checks on staged files.

**Frontend (React + TypeScript):**

* Linting: enforce recommended rules for React and TypeScript, including hooks and accessibility rules.
* Formatting: opinionated formatter with consistent rules shared via project config.
* Type checks: strict TypeScript settings for new/modified files.
* Pre-commit hooks: format + lint + typecheck incrementally.

**Shared:**

* Commit message convention (e.g., Conventional Commits) for changelog automation.
* Lint configs live in repo root for discoverability; document command aliases in README.

---

## 15) Testing Strategy (What to Test & Why)

**Test Pyramid:** Prioritize fast, deterministic unit tests; selective integration tests; minimal e2e smoke.

**Backend:**

* **Unit tests:** provider adapters (mock network), prompt assembly, memory read/write, RAG retrieval logic (mock embeddings/vector store), tool interface (web search) with timeout and error cases.
* **Integration tests:** `/chat` happy path; `/rag/ingest` + retrieval; DB migrations; LangSmith tracing hooks (mock client).
* **Contract tests:** Provider adapter interface compliance; tool input/output schema validation.
* **Coverage target:** ≥80% lines/branches on backend packages critical to request flow.

**Frontend:**

* **Unit/component tests:** chat components, toggles for RAG/search, citation rendering.
* **Integration tests (light):** API boundary mocks for `/chat` to verify UX states (loading, streamed updates, error).
* **Accessibility checks:** basic axe-style rules on key pages.

**Data & Fixtures:**

* Golden prompts/outputs for regression; small RAG corpus for deterministic retrieval; mock search responses.
* Seed scripts for local test DB.

**Non-Goals:** Full browser e2e suite; heavy load tests in CI (run separately).

---

## 16) Simple CI Pipeline (Design, No YAML)

**Triggering:** On pull request and push to main; nightly scheduled eval optional.

**Jobs:**

1. **Lint**

   * Backend: run linter + formatter check + (optional) type check.
   * Frontend: run linter + formatter check + TypeScript compile.
2. **Test**

   * Backend unit + integration tests (DB spun up via service container).
   * Frontend unit/component tests.
   * Upload coverage artifacts; fail if below thresholds.
3. **Build**

   * Build backend & frontend Docker images.
   * Validate container healthchecks start locally in CI environment.
   * (Optional) Push images on main branch/tag.
4. **Evaluate (optional but recommended)**

   * Run small evaluation suite; compare to baseline; publish summary artifact.
5. **Security (optional)**

   * Dependency vulnerability scan; secret scanning.

**Caching:** Node and Python dependency caches between runs for speed.
**Artifacts:** Coverage reports, eval report, built images (if using CI registry).
**Branch Protection:** Require Lint + Test to pass; require code review; enforce `main` protections.
**Status Badges:** Expose overall CI, coverage, and (optionally) docs build status in README.

---

## 17) Acceptance Criteria Addendum (for Lint/Tests/CI)

* `make lint` and `make test` succeed locally and in CI on a clean clone.
* CI runs Lint → Test → Build for PRs; blocks merge on failures.
* Coverage thresholds enforced (backend ≥80%, frontend ≥70% or agreed baseline).
* A failing test in provider adapter or tool schema prevents release.
* On merge to `main`, images build successfully and pass healthchecks.

---

## 18) Repository Structure Map (No Code)

```
repo-root/
├─ backend/
│  ├─ api/                 # HTTP endpoints: /chat, /status, /memory, /rag
│  ├─ orchestrator/        # Prompt assembly, provider calls, tool/RAG orchestration
│  ├─ providers/           # OpenAI adapter (default) + swappable provider interfaces
│  ├─ memory/              # Short-term window + optional long-term store
│  ├─ rag/                 # Ingestion, embeddings, pgvector retrieval, citation packaging
│  ├─ tools/               # MCP-like Web Search tool contract, validators, clients
│  ├─ observability/       # LangSmith tracing helpers, cost/latency tagging
│  ├─ security/            # PII redaction, allow/deny lists, moderation hooks
│  ├─ config/              # Env validation, feature flags, prompt templates
│  ├─ tests/               # Unit/integration tests & fixtures for backend
│  └─ pyproject.toml       # or requirements + tooling configs
├─ frontend/
│  ├─ src/
│  │  ├─ components/       # Chat UI, message list, citation panel, toggles
│  │  ├─ pages/            # App shell, settings
│  │  ├─ lib/              # API client, types, helpers
│  │  └─ types/            # Shared TypeScript types
│  ├─ public/
│  └─ tests/               # Unit/component tests (mocks for /chat)
├─ docs/
│  ├─ README.md            # Quickstart + architecture + troubleshooting
│  ├─ Setup.md             # Backend/Frontend setup & secrets
│  ├─ Providers.md         # Swap OpenAI → other provider
│  ├─ Memory-RAG.md        # Design + how-tos
│  ├─ Tools.md             # Web Search tool policy & schemas
│  ├─ Observability.md     # LangSmith traces, dashboards
│  ├─ Deploy.md            # Docker/compose, env matrix, backups
│  ├─ Security.md          # PII, RLS, retention, incident playbooks
│  └─ Evaluation.md        # (Optional) local evaluation notes
├─ infra/
│  ├─ docker/              # Dockerfiles for backend/frontend
│  ├─ compose/             # docker-compose.yml, env templates
│  └─ scripts/             # Migration and ops scripts (no secrets)
├─ .github/workflows/      # CI pipeline (lint → test → build)
├─ Makefile                # Standardized developer tasks
├─ .env.example            # Document required env vars
├─ CHANGELOG.md            # Release notes (if using Conventional Commits)
├─ CONTRIBUTING.md         # Contributor guide & code standards
└─ LICENSE                 # Project license
```

---

**End of PRD v2.3 — CI without Evaluate job + Repo Structure Map**
