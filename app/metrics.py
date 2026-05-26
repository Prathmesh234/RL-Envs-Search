from prometheus_client import Counter, Gauge, Histogram

embedding_latency_seconds = Histogram(
    "embedding_latency_seconds",
    "Time to embed a single text",
)

insert_latency_seconds = Histogram(
    "insert_latency_seconds",
    "Time to insert a single document into Azure AI Search",
)

queue_depth = Gauge(
    "queue_depth",
    "Current items in the ingestion asyncio queue",
)

ingest_success_total = Counter(
    "ingest_success_total",
    "Successfully inserted documents",
)

ingest_error_total = Counter(
    "ingest_error_total",
    "Failed inserts",
)

search_latency_seconds = Histogram(
    "search_latency_seconds",
    "End-to-end search request latency",
)

search_requests_total = Counter(
    "search_requests_total",
    "Total search requests served",
)
