from azure.core.credentials import AzureKeyCredential
from azure.search.documents import SearchClient
from azure.search.documents.indexes import SearchIndexClient
from azure.search.documents.indexes.models import (
    HnswAlgorithmConfiguration,
    SearchField,
    SearchFieldDataType,
    SearchIndex,
    SimpleField,
    VectorSearch,
    VectorSearchProfile,
)

from .config import settings
from .embedding import EMBEDDING_DIM
from .metrics import insert_latency_seconds

INDEX_NAME = settings.azure_search_index_name
_HNSW_CONFIG_NAME = "hnsw-config"
_HNSW_PROFILE_NAME = "hnsw-profile"


def _credential() -> AzureKeyCredential:
    return AzureKeyCredential(settings.azure_search_api_key)


def _index_client() -> SearchIndexClient:
    return SearchIndexClient(
        endpoint=settings.azure_search_endpoint,
        credential=_credential(),
    )


def _search_client() -> SearchClient:
    return SearchClient(
        endpoint=settings.azure_search_endpoint,
        index_name=INDEX_NAME,
        credential=_credential(),
    )


def build_index() -> SearchIndex:
    fields = [
        SimpleField(
            name="env_id",
            type=SearchFieldDataType.String,
            key=True,
            filterable=True,
        ),
        SearchField(
            name="env_definition",
            type=SearchFieldDataType.String,
            searchable=True,
        ),
        SearchField(
            name="env_definition_vector",
            type=SearchFieldDataType.Collection(SearchFieldDataType.Single),
            searchable=True,
            vector_search_dimensions=EMBEDDING_DIM,
            vector_search_profile_name=_HNSW_PROFILE_NAME,
        ),
        SimpleField(
            name="use_case",
            type=SearchFieldDataType.String,
            filterable=True,
        ),
        SimpleField(
            name="registry_url",
            type=SearchFieldDataType.String,
        ),
    ]

    vector_search = VectorSearch(
        algorithms=[HnswAlgorithmConfiguration(name=_HNSW_CONFIG_NAME)],
        profiles=[
            VectorSearchProfile(
                name=_HNSW_PROFILE_NAME,
                algorithm_configuration_name=_HNSW_CONFIG_NAME,
            )
        ],
    )

    return SearchIndex(name=INDEX_NAME, fields=fields, vector_search=vector_search)


def init_index() -> dict:
    """Idempotent: creates the index if missing, updates schema otherwise."""
    client = _index_client()
    index = build_index()
    result = client.create_or_update_index(index)
    return {"index_name": result.name, "status": "ready"}


class InsertEmbeddingService:
    """Upserts a single document into Azure AI Search. Idempotent on env_id."""

    def __init__(self, client: SearchClient | None = None):
        self._client = client or _search_client()

    def insert(
        self,
        env_id: str,
        env_definition: str,
        env_definition_vector: list[float],
        use_case: str,
        registry_url: str,
    ) -> dict:
        doc = {
            "env_id": env_id,
            "env_definition": env_definition,
            "env_definition_vector": env_definition_vector,
            "use_case": use_case,
            "registry_url": registry_url,
        }
        with insert_latency_seconds.time():
            results = self._client.merge_or_upload_documents(documents=[doc])
        succeeded = all(r.succeeded for r in results)
        return {"env_id": env_id, "succeeded": succeeded}
