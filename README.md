# RL Environment Search System

An intelligent search engine for reinforcement learning environments. Users can describe what they need in natural language, and the system retrieves the most relevant environments from the index using embedding-based HNSW vector search.

## Documentation
* **[Architecture Guide](ARCHITECTURE.md)**: Visual architecture diagram and detailed component explanations.
* **[Functional Specification](FUNCTIONAL_SPEC.MD)**: API schemas, service specs, and implementation phases.
* **[Client Guide](CLIENT.MD)**: Client specifications and documentation.

## Quick Start
1. Copy the environment template:
   ```bash
   cp .env.example .env
   ```
2. Populate `.env` with your OpenAI and Azure AI Search credentials.
3. Launch the local services:
   ```bash
   ./run.sh
   ```
   This starts the FastAPI Backend (`http://localhost:8000`) and Prometheus (`http://localhost:9090`).
