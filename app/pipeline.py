import asyncio
import logging
import time
from dataclasses import dataclass

from .embedding import EmbeddingService
from .file_logging import log_ingestion
from .metrics import ingest_error_total, ingest_success_total, queue_depth
from .search_index import InsertEmbeddingService

log = logging.getLogger(__name__)

_SENTINEL = object()


@dataclass
class IngestItem:
    env_id: str
    env_definition: str
    use_case: str
    registry_url: str


class IngestionPipeline:
    """Single producer (any caller of `enqueue`) → single consumer task.

    Lifecycle: call `start()` once at app startup, `stop()` at shutdown.
    `stop()` drains the queue by placing a sentinel and awaiting the consumer.
    """

    def __init__(
        self,
        embedding_service: EmbeddingService | None = None,
        insert_service: InsertEmbeddingService | None = None,
    ):
        self._queue: asyncio.Queue = asyncio.Queue()
        self._embedding = embedding_service or EmbeddingService()
        self._insert = insert_service or InsertEmbeddingService()
        self._consumer_task: asyncio.Task | None = None

    async def start(self) -> None:
        if self._consumer_task is not None:
            return
        self._consumer_task = asyncio.create_task(
            self._consume(), name="ingest-consumer"
        )
        log.info("Ingestion consumer started")

    async def stop(self) -> None:
        if self._consumer_task is None:
            return
        await self._queue.put(_SENTINEL)
        await self._consumer_task
        self._consumer_task = None
        log.info("Ingestion consumer stopped")

    async def enqueue(self, items: list[IngestItem]) -> int:
        for item in items:
            await self._queue.put(item)
        queue_depth.set(self._queue.qsize())
        return len(items)

    def queue_size(self) -> int:
        return self._queue.qsize()

    async def _consume(self) -> None:
        while True:
            item = await self._queue.get()
            queue_depth.set(self._queue.qsize())
            try:
                if item is _SENTINEL:
                    return
                await self._process(item)
            finally:
                self._queue.task_done()

    async def _process(self, item: IngestItem) -> None:
        embedding_ms = 0.0
        insert_ms = 0.0
        start = time.perf_counter()
        try:
            t0 = time.perf_counter()
            vector = await self._embedding.embed(item.env_definition)
            embedding_ms = (time.perf_counter() - t0) * 1000

            t1 = time.perf_counter()
            await asyncio.to_thread(
                self._insert.insert,
                env_id=item.env_id,
                env_definition=item.env_definition,
                env_definition_vector=vector,
                use_case=item.use_case,
                registry_url=item.registry_url,
            )
            insert_ms = (time.perf_counter() - t1) * 1000

            ingest_success_total.inc()
            log_ingestion(
                env_id=item.env_id,
                use_case=item.use_case,
                embedding_ms=embedding_ms,
                insert_ms=insert_ms,
                total_ms=(time.perf_counter() - start) * 1000,
                status="success",
            )
        except Exception as exc:
            ingest_error_total.inc()
            log.exception("Failed to ingest env_id=%s", item.env_id)
            log_ingestion(
                env_id=item.env_id,
                use_case=item.use_case,
                embedding_ms=embedding_ms,
                insert_ms=insert_ms,
                total_ms=(time.perf_counter() - start) * 1000,
                status="error",
                error=str(exc),
            )
