# System Architecture

This document describes the software architecture and system design of the Reinforcement Learning (RL) Environment Search System.

## Architecture Diagram

![RL Environment Search System Architecture](architecture_diagram.png)

---

## Component Breakdown

The application is structured into four main layers: the Client Layer, the FastAPI Backend Service, External APIs/Databases, and the Observability Stack.

### 1. Ingestion Pipeline (Asynchronous Producer-Consumer)
When raw environment definitions are sent to the `/ingest` endpoint:
* **Producer**: Receives the batch of synthetic environment definitions and pushes each definition onto an in-memory `asyncio.Queue`.
* **asyncio.Queue**: Serves as a buffer to throttle API requests and decouple the request handler from external API limits.
* **Consumer**: Runs as a background task. It pulls raw documents from the queue, invokes the `EmbeddingService` to get the vector representation, and sends the payload to the `InsertEmbeddingService`.

### 2. Services
* **Embedding Service**: Connects to the external **OpenAI API** (`text-embedding-3-large`) to generate 3072-dimensional vector representations of environment definitions.
* **Insert Service & Search Index Service**: Communicates with **Azure AI Search** to build/maintain the search index. It indexes the environment definition vector, metadata fields (obs/action space, framework, reward, use-case classification), and the Azure Container Registry (ACR) image path.
* **Search Service**: Receives client queries, embeds the queries via the `EmbeddingService`, and queries Azure AI Search using HNSW vector similarity search with optional metadata pre-filtering (e.g., filtering by `use_case`).

### 3. Observability
* **Prometheus**: Automatically scrapes the `/metrics` endpoint of the FastAPI app to gather telemetry such as:
  * Ingestion queue depth (`queue_depth`)
  * Latency histograms for OpenAI embeddings, Azure inserts, and end-to-end searches
  * Success and error counters
