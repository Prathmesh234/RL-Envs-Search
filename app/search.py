import asyncio

from azure.search.documents.models import VectorizedQuery

from .embedding import EmbeddingService
from .search_index import _search_client


class SearchService:
    """Vector search over the RL envs index using HNSW.

    Excludes the embedding vector from results to keep payloads small.
    """

    _VECTOR_FIELD = "env_definition_vector"
    _RESULT_FIELDS = ["env_id", "env_definition", "use_case", "registry_url"]

    def __init__(
        self,
        embedding_service: EmbeddingService | None = None,
        client=None,
    ):
        self._embedding = embedding_service or EmbeddingService()
        self._client = client or _search_client()

    async def search(
        self,
        query: str,
        top: int = 10,
        use_case: str | None = None,
    ) -> list[dict]:
        query_vector = await self._embedding.embed(query)
        vector_query = VectorizedQuery(
            vector=query_vector,
            k_nearest_neighbors=top,
            fields=self._VECTOR_FIELD,
        )
        filter_expr = f"use_case eq '{use_case}'" if use_case else None

        def _run() -> list[dict]:
            results = self._client.search(
                search_text=None,
                vector_queries=[vector_query],
                filter=filter_expr,
                select=self._RESULT_FIELDS,
                top=top,
            )
            out = []
            for r in results:
                out.append(
                    {
                        "env_id": r["env_id"],
                        "env_definition": r["env_definition"],
                        "use_case": r["use_case"],
                        "registry_url": r["registry_url"],
                        "score": r["@search.score"],
                    }
                )
            return out

        return await asyncio.to_thread(_run)

    def document_count(self) -> int:
        return self._client.get_document_count()
