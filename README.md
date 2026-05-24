# OkChat Backend

Production-oriented AI chatbot backend built with FastAPI, PostgreSQL, pgvector, Redis, RabbitMQ, Celery, and Docker Compose. It is intentionally not Kubernetes and not serverless; the same service topology can run locally, on a VM, or on a container platform.

## Architecture

The app uses clean architecture boundaries where they buy clarity:

- `api`: REST, SSE streaming, WebSocket, health, auth, and RAG HTTP adapters.
- `services`: application orchestration, authentication, and AI provider abstraction.
- `repositories`: async SQLAlchemy persistence gateways.
- `models`: SQLAlchemy domain persistence models.
- `schemas`: Pydantic v2 request and response contracts.
- `agents`: planner policy for memory, tools, RAG, and future planner/executor agents.
- `tools`: typed tool framework plus a production-shaped current-time tool.
- `memory`: short and long-term memory manager plus context compression.
- `rag`: chunking, ingestion, embeddings, vector retrieval.
- `workers`: Celery background jobs over RabbitMQ.
- `events`: Redis Streams event bus for future channel fan-out.
- `middleware`: error handling, request context, and rate limiting support.
- `observability`: structured JSON logging and Prometheus metrics.
- `tests`: focused unit tests for deterministic policy and chunking logic.

The conversation orchestrator is the center of the application layer. It persists user messages, asks a planner whether to use memory/tools/RAG/compression, executes tools through a registry, retrieves relevant chunks from pgvector, builds an LLM prompt from durable context, streams or completes the answer, persists the assistant response, and updates memory.

## Folder Structure

```text
app/
  api/routes/          HTTP, SSE, WebSocket adapters
  agents/              planner and future multi-agent contracts
  core/                settings, database, Redis, security, exceptions
  events/              Redis Streams bus
  memory/              long-term memory and compression
  middleware/          errors, request context, rate limiting
  models/              SQLAlchemy models
  observability/       logging and metrics
  rag/                 chunking, ingestion, vector retrieval
  repositories/        persistence access
  schemas/             Pydantic DTOs
  services/            orchestration, auth, LLM providers
  tools/               tool registry and implementations
  workers/             Celery app and tasks
alembic/               database migrations
scripts/               operational scripts
tests/                 unit tests
```

## Quick Start

```bash
make copy-env
docker compose up --build
docker compose run --rm api alembic upgrade head
```

API docs are at `http://localhost:8000/docs`. Metrics are at `http://localhost:8000/metrics`.

## Auth Flow

```bash
curl -X POST http://localhost:8000/api/v1/auth/register \
  -H "content-type: application/json" \
  -d '{"email":"user@example.com","password":"strong-password-123"}'

curl -X POST http://localhost:8000/api/v1/auth/login \
  -H "content-type: application/json" \
  -d '{"email":"user@example.com","password":"strong-password-123"}'
```

Use the returned bearer token for chat and RAG requests.

## Streaming Chat

```bash
curl -N -X POST http://localhost:8000/api/v1/chat \
  -H "authorization: Bearer $TOKEN" \
  -H "content-type: application/json" \
  -d '{"message":"What time is it today?","stream":true,"use_tools":true,"use_rag":true}'
```

The endpoint returns Server-Sent Events with `conversation`, `tools`, `citations`, `delta`, and `done` events.

## WebSocket Chat

Connect to:

```text
ws://localhost:8000/api/v1/ws/chat?token=$TOKEN
```

Send:

```json
{"message":"Answer using my documents if relevant","use_rag":true,"use_tools":true}
```

The socket streams the same event shape as the SSE endpoint.

## RAG Ingestion

Synchronous API ingestion:

```bash
curl -X POST http://localhost:8000/api/v1/rag/documents \
  -H "authorization: Bearer $TOKEN" \
  -H "content-type: application/json" \
  -d '{"source":"handbook","title":"Handbook","content":"Your document text here"}'
```

Background ingestion can call the Celery task `rag.ingest_document`, or use `scripts/example_ingest.py` inside the API container.

## AI Providers

Local development defaults to `LLM_PROVIDER=development`, which is deterministic and requires no network. For production, set:

```env
LLM_PROVIDER=openai_compatible
LLM_BASE_URL=https://api.openai.com/v1
LLM_API_KEY=...
LLM_CHAT_MODEL=gpt-4.1-mini
LLM_EMBEDDING_MODEL=text-embedding-3-small
```

Any OpenAI-compatible provider can be swapped in behind `AIProvider` without changing the orchestrator.

## Production Notes

- Put API and worker containers behind a managed load balancer or reverse proxy.
- Run multiple API and worker replicas with Docker Compose profiles, VM process managers, or a container service.
- Keep Postgres, Redis, and RabbitMQ managed when possible.
- Configure CORS explicitly in production.
- Rotate `JWT_SECRET_KEY`; never use `.env.example` secrets.
- Use Alembic for every schema change.
- Add provider-specific moderation, audit logging, and data retention policies before handling regulated data.
