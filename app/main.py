from contextlib import asynccontextmanager
import time
from typing import Literal

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import Response
from prometheus_client import CONTENT_TYPE_LATEST, generate_latest
from pydantic import BaseModel, Field

from .config import settings
from .file_logging import log_search
from .metrics import search_latency_seconds, search_requests_total
from .pipeline import IngestionPipeline, IngestItem
from .search import SearchService
from .search_index import init_index

UseCase = Literal[
    "computer_use",
    "robotics",
    "game_playing",
    "navigation",
    "multi_agent",
    "manipulation",
]


@asynccontextmanager
async def lifespan(app: FastAPI):
    app.state.pipeline = IngestionPipeline()
    app.state.search = SearchService()
    await app.state.pipeline.start()
    try:
        yield
    finally:
        await app.state.pipeline.stop()


app = FastAPI(title="RL Environment Search", lifespan=lifespan)


class EnvDefinitionInput(BaseModel):
    env_id: str
    env_definition: str
    use_case: UseCase
    registry_url: str


class IngestRequest(BaseModel):
    envs: list[EnvDefinitionInput] = Field(..., min_length=1)


class SearchRequest(BaseModel):
    query: str = Field(..., min_length=1)
    top: int = Field(10, ge=1, le=50)
    use_case: UseCase | None = None


@app.get("/health")
async def health() -> dict:
    return {"status": "ok", "env": settings.app_env}


@app.get("/metrics")
async def metrics() -> Response:
    return Response(generate_latest(), media_type=CONTENT_TYPE_LATEST)


@app.post("/index/init")
async def index_init() -> dict:
    try:
        return init_index()
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc


@app.post("/ingest")
async def ingest(req: IngestRequest, request: Request) -> dict:
    pipeline: IngestionPipeline = request.app.state.pipeline
    items = [IngestItem(**env.model_dump()) for env in req.envs]
    enqueued = await pipeline.enqueue(items)
    return {"enqueued": enqueued, "queue_depth": pipeline.queue_size()}


@app.post("/search")
async def search(req: SearchRequest, request: Request) -> dict:
    service: SearchService = request.app.state.search
    search_requests_total.inc()
    start = time.perf_counter()
    try:
        results = await service.search(
            query=req.query, top=req.top, use_case=req.use_case
        )
    except Exception as exc:
        elapsed_ms = (time.perf_counter() - start) * 1000
        search_latency_seconds.observe(elapsed_ms / 1000.0)
        log_search(
            query=req.query,
            use_case=req.use_case,
            top=req.top,
            result_count=0,
            latency_ms=elapsed_ms,
            error=str(exc),
        )
        raise HTTPException(status_code=500, detail=str(exc)) from exc

    elapsed_ms = (time.perf_counter() - start) * 1000
    search_latency_seconds.observe(elapsed_ms / 1000.0)
    log_search(
        query=req.query,
        use_case=req.use_case,
        top=req.top,
        result_count=len(results),
        latency_ms=elapsed_ms,
    )
    return {"query": req.query, "count": len(results), "results": results}


def _histogram_sum_count(hist) -> tuple[float, float]:
    for metric in hist.collect():
        total = next(
            (s.value for s in metric.samples if s.name.endswith("_sum")), 0.0
        )
        count = next(
            (s.value for s in metric.samples if s.name.endswith("_count")), 0.0
        )
        return total, count
    return 0.0, 0.0


def _counter_value(counter) -> float:
    for metric in counter.collect():
        return next(
            (s.value for s in metric.samples if s.name.endswith("_total")), 0.0
        )
    return 0.0


@app.get("/analytics")
async def analytics(request: Request) -> dict:
    service: SearchService = request.app.state.search
    try:
        total = service.document_count()
    except Exception:
        total = None

    total_seconds, count = _histogram_sum_count(search_latency_seconds)
    avg_latency = (total_seconds / count) if count else 0.0

    return {
        "total_indexed_envs": total,
        "queries_served": int(_counter_value(search_requests_total)),
        "avg_search_latency_seconds": avg_latency,
    }
