# Client Guide

Five steps to go from a fresh clone to a working search service.

---

## 1. Set up `.env`

The service reads secrets from a `.env` file in the project root. Copy the
template and fill in the three required values:

```bash
cp .env.example .env
```

Then edit `.env`:

```bash
# Required
OPENAI_API_KEY=sk-...                          # your OpenAI key
AZURE_SEARCH_ENDPOINT=https://<svc>.search.windows.net
AZURE_SEARCH_API_KEY=...                        # admin key from Azure portal

# Optional (sane defaults)
AZURE_SEARCH_INDEX_NAME=rl-envs
APP_ENV=development
LOG_LEVEL=info
```

If anything required is missing, `docker compose` will refuse to start and
tell you exactly which variable is unset.

---

## 2. Start the container

```bash
./run.sh             # foreground (Ctrl+C to stop)
./run.sh -d          # background (detached)
```

`run.sh` builds the image, starts the API at **http://localhost:8000** and
Prometheus at **http://localhost:9090**.

To stop a detached stack:
```bash
docker compose down
```

---

## 3. Run an indexing job

The repo ships with **`synthetic_data.json`** — 58 sample RL environments
covering all six `use_case` categories, including 10 GPU-accelerated
benchmarks (Isaac Gym/Lab, Brax, Madrona, Warp, EnvPool, Waymax).

First, create the search index (idempotent, one time per index):
```bash
curl -X POST http://localhost:8000/index/init
```

Then ingest the sample data:
```bash
curl -X POST http://localhost:8000/ingest \
  -H "Content-Type: application/json" \
  -d @synthetic_data.json
```

You'll get back:
```json
{ "enqueued": 58, "queue_depth": 58 }
```

The pipeline embeds and indexes each env one at a time in the background.
Wait ~30 seconds for it to drain.

---

## 4. Check metrics

### A) HTTP endpoints

**Quick stats:**
```bash
curl http://localhost:8000/analytics
```
```json
{
  "total_indexed_envs": 18,
  "queries_served": 7,
  "avg_search_latency_seconds": 0.42
}
```

**Raw Prometheus metrics:**
```bash
curl http://localhost:8000/metrics
```

**Prometheus UI** (charts, ad-hoc PromQL): open http://localhost:9090
Try queries like `search_requests_total` or
`rate(embedding_latency_seconds_sum[1m])`.

### B) Text log files (live, mirrored to host `./logs/`)

The container writes to `/app/logs/` which is bind-mounted to your local
`./logs/` directory, so you can tail the files directly from your machine —
every ingestion and search appends a line in real time.

```bash
# Tail both live (Ctrl+C to stop)
tail -f logs/ingestion.txt logs/search.txt

# Print everything so far
cat logs/ingestion.txt
cat logs/search.txt
```

Sample lines:
```
2026-05-26T21:57:51.565522Z env_id=cartpole-v1 use_case=game_playing embedding_ms=740.75 insert_ms=375.94 total_ms=1116.70 status=success
2026-05-26T21:57:59.374360Z query="walking robot" use_case=any top=2 results=2 latency_ms=911.02
```

Files persist across `docker compose down` because they live on the host. To
start fresh, delete them: `rm logs/*.txt`.

---

## 5. Test `/search`

### Plain semantic search
```bash
curl -X POST http://localhost:8000/search \
  -H "Content-Type: application/json" \
  -d '{"query": "walking robot learning to balance", "top": 5}'
```

### Search with a `use_case` filter
Valid values: `computer_use`, `robotics`, `game_playing`, `navigation`,
`multi_agent`, `manipulation`.

```bash
curl -X POST http://localhost:8000/search \
  -H "Content-Type: application/json" \
  -d '{
    "query": "pick up and stack blocks",
    "top": 3,
    "use_case": "manipulation"
  }'
```

### A few more example queries
```bash
# Navigation
curl -X POST http://localhost:8000/search -H "Content-Type: application/json" \
  -d '{"query":"agent navigating through a maze with walls"}'

# Atari-style pixel games
curl -X POST http://localhost:8000/search -H "Content-Type: application/json" \
  -d '{"query":"classic arcade game with pixel observations"}'

# Computer use
curl -X POST http://localhost:8000/search -H "Content-Type: application/json" \
  -d '{"query":"automate the web browser to fill out a form"}'
```

Each response includes the matched env_id, env_definition, use_case,
registry_url, and a similarity score.
