from openai import AsyncOpenAI

from .config import settings
from .metrics import embedding_latency_seconds

EMBEDDING_MODEL = "text-embedding-3-large"
EMBEDDING_DIM = 1024


class EmbeddingService:
    """Async wrapper around OpenAI text-embedding-3-large.

    The OpenAI SDK retries transient errors (including rate limits) internally.
    """

    def __init__(self, client: AsyncOpenAI | None = None, max_retries: int = 5):
        self._client = client or AsyncOpenAI(
            api_key=settings.openai_api_key,
            max_retries=max_retries,
        )

    async def embed(self, text: str) -> list[float]:
        with embedding_latency_seconds.time():
            response = await self._client.embeddings.create(
                model=EMBEDDING_MODEL,
                input=text,
                dimensions=EMBEDDING_DIM,
            )
        return response.data[0].embedding
