# RL Environment Search System — Functional Spec

## Overview

A search system for reinforcement learning environments. Users describe what they need in natural language; the system returns relevant RL environments stored in Azure Container Registry, retrieved via embedding-based vector search over Azure AI Search.

---

## Stack

| Component | Choice |
|---|---|
| Embeddings | OpenAI `text-embedding-3-large` |
| Vector DB | Azure AI Search (HNSW) |
| Backend | FastAPI |
| Package manager | uv |
| Observability | Prometheus |
| Queue | asyncio Queue (single producer, single consumer) |

---

## Index Schema

```
env_id                  string        unique identifier
env_definition          string        ground truth: NL description + structured fields
env_definition_vector   float[]       embedding of env_definition (3072-dim)
use_case                string        enum filter: computer_use | robotics | game_playing
                                      | navigation | multi_agent | manipulation
registry_url            string        ACR pointer e.g. myregistry.azurecr.io/envs/hopper:latest
```

`env_definition` format:
```
A continuous control environment where an agent learns to walk forward...
Observation space: Box(11,) | Action space: Box(3,) | Reward: forward velocity
Framework: MuJoCo | Max steps: 1000
```

---

## Services

### 1. EmbeddingService
- Wraps OpenAI `text-embedding-3-large`
- Single method: `async embed(text: str) -> list[float]`
- Handles retries and rate limit errors

### 2. Producer-Consumer Pipeline
- **Producer**: accepts a batch of synthetic env definitions, pushes each onto an `asyncio.Queue`
- **Consumer**: pulls items off the queue, calls `EmbeddingService.embed()`, then calls `InsertEmbeddingService.insert()`
- Single producer, single consumer — no concurrency complexity
- Graceful shutdown via sentinel value on queue

### 3. InsertEmbeddingService
- Takes embedding vector + metadata (env_id, env_definition, use_case, registry_url)
- Upserts document into Azure AI Search index
- Idempotent on `env_id` — safe to re-run

### 4. Search API (Client-facing)
- Takes a natural language query
- Embeds query via `EmbeddingService`
- Runs vector search over Azure AI Search (HNSW)
- Supports optional `use_case` pre-filter
- Returns ranked list of environments with `env_id`, `env_definition`, `registry_url`, and score

---

## Synthetic Data

Dummy env definitions covering all `use_case` categories. Each entry includes:
- Natural language description
- Structured fields (obs/action space, reward, framework, max steps)
- Dummy ACR URL e.g. `dummyregistry.azurecr.io/envs/<env_id>:latest`

Generate ~50 entries spread across all use_case values.

---

## API Endpoints

| Method | Endpoint | Description |
|---|---|---|
| POST | `/ingest` | Start ingestion — accepts list of env definitions, triggers producer |
| POST | `/search` | Search query — returns ranked env results |
| GET | `/metrics` | Prometheus metrics scrape endpoint |
| GET | `/analytics` | Basic stats: total indexed envs, queries served, avg latency |
| GET | `/health` | Health check — returns service status |
| POST | `/index/init` | Initialize Azure AI Search index (idempotent) |

---

## Prometheus Metrics

| Metric | Type | Description |
|---|---|---|
| `embedding_latency_seconds` | Histogram | Time to embed a single text |
| `insert_latency_seconds` | Histogram | Time to insert into Azure AI Search |
| `search_latency_seconds` | Histogram | End-to-end search request latency |
| `queue_depth` | Gauge | Current items in asyncio queue |
| `ingest_success_total` | Counter | Successfully inserted documents |
| `ingest_error_total` | Counter | Failed inserts |
| `search_requests_total` | Counter | Total search requests served |

---

## Environment Configuration

`.env.example` to be committed to the repo. Actual `.env` gitignored.

```bash
# OpenAI
OPENAI_API_KEY=your_openai_api_key_here

# Azure AI Search
AZURE_SEARCH_ENDPOINT=https://<your-service>.search.windows.net
AZURE_SEARCH_API_KEY=your_azure_search_api_key_here
AZURE_SEARCH_INDEX_NAME=rl-envs

# Azure Container Registry (for registry_url validation, optional)
ACR_LOGIN_SERVER=dummyregistry.azurecr.io

# App
APP_ENV=development         # development | production
LOG_LEVEL=info
```

---

## Docker

Single `Dockerfile` at repo root. Multi-stage build — builder installs deps via `uv`, final image is lean.

```
FROM python:3.11-slim AS builder
# install uv, sync deps from pyproject.toml

FROM python:3.11-slim
# copy installed packages + app code
# expose port 8000
# CMD: uvicorn app.main:app
```

`docker-compose.yml` for local development:
- `app` service — mounts `.env`, exposes `8000`
- `prometheus` service — scrapes `/metrics` on app, exposes `9090`

Usage after clone:
```bash
cp .env.example .env
# fill in keys
docker compose up
```

**No keys are ever hardcoded. All secrets come from `.env` only.**

---

## Phases

### Phase 1 — Core Infrastructure
- Project scaffolding with `uv`, FastAPI app skeleton
- `EmbeddingService` with OpenAI `text-embedding-3-large`
- `InsertEmbeddingService` with Azure AI Search upsert
- `/index/init` endpoint to create index schema
- `/health` endpoint
- Basic Prometheus setup (`/metrics`)

**Exit criteria:** Can embed a string and insert a document into Azure AI Search manually.

---

### Phase 2 — Ingestion Pipeline
- `asyncio` producer-consumer pipeline
- Synthetic data generation (~50 envs across all use_case values, dummy ACR URLs)
- `/ingest` endpoint that accepts env list and kicks off producer
- Prometheus metrics: `queue_depth`, `embedding_latency_seconds`, `ingest_success_total`, `ingest_error_total`
- Graceful shutdown handling

**Exit criteria:** POST to `/ingest` with synthetic data fully indexes all envs into Azure AI Search.

---

### Phase 3 — Search, Observability & Reproducibility
- `/search` endpoint with optional `use_case` filter
- `/analytics` endpoint (total indexed, queries served, avg latency)
- `search_latency_seconds` and `search_requests_total` metrics
- End-to-end test: ingest synthetic data → query → verify relevant results returned
- `Dockerfile` (multi-stage, uv-based)
- `docker-compose.yml` with app + prometheus services
- `.env.example` with all required keys documented

**Exit criteria:** Full round-trip working. Prometheus dashboard shows all metrics. Search returns sensible results for natural language queries. `docker compose up` from a fresh clone (with `.env` filled) runs the entire system with no additional setup.