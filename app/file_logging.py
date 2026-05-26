"""Simple append-only text logs for ingestion and search events.

Each call writes one line. Format: ISO-8601 UTC timestamp followed by
`key=value` pairs separated by spaces.
"""

from __future__ import annotations

import os
import threading
from datetime import datetime, timezone
from pathlib import Path

LOGS_DIR = Path("logs")
_LOCK = threading.Lock()


def _now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.%fZ")


def _append(filename: str, line: str) -> None:
    LOGS_DIR.mkdir(parents=True, exist_ok=True)
    path = LOGS_DIR / filename
    with _LOCK:
        with path.open("a", encoding="utf-8", buffering=1) as f:
            f.write(line.rstrip("\n") + "\n")
            f.flush()
            try:
                os.fsync(f.fileno())
            except OSError:
                pass


def log_ingestion(
    env_id: str,
    use_case: str,
    embedding_ms: float,
    insert_ms: float,
    total_ms: float,
    status: str,
    error: str | None = None,
) -> None:
    parts = [
        _now(),
        f"env_id={env_id}",
        f"use_case={use_case}",
        f"embedding_ms={embedding_ms:.2f}",
        f"insert_ms={insert_ms:.2f}",
        f"total_ms={total_ms:.2f}",
        f"status={status}",
    ]
    if error:
        parts.append(f'error="{error[:200]}"')
    _append("ingestion.txt", " ".join(parts))


def log_search(
    query: str,
    use_case: str | None,
    top: int,
    result_count: int,
    latency_ms: float,
    error: str | None = None,
) -> None:
    safe_query = query.replace('"', "'")
    parts = [
        _now(),
        f'query="{safe_query[:200]}"',
        f"use_case={use_case or 'any'}",
        f"top={top}",
        f"results={result_count}",
        f"latency_ms={latency_ms:.2f}",
    ]
    if error:
        parts.append(f'error="{error[:200]}"')
    _append("search.txt", " ".join(parts))
