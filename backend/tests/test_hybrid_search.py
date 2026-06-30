from unittest.mock import MagicMock, patch

from app.models.schemas import SearchFilters
from app.retrieval.hybrid_search import HybridSearch


def test_hybrid_search_fuses_vector_and_keyword():
    vector_store = MagicMock()
    vector_store.vector_search.return_value = [
        {"chunk_id": "a", "content": "story PROJ-1", "score": 0.9, "metadata": {}},
        {"chunk_id": "b", "content": "other", "score": 0.5, "metadata": {}},
    ]
    vector_store.keyword_search.return_value = [
        {"chunk_id": "b", "content": "other", "score": 1.0, "metadata": {}},
        {"chunk_id": "c", "content": "PROJ-99", "score": 1.0, "metadata": {}},
    ]

    search = HybridSearch(vector_store=vector_store)
    results = search.search("PROJ-1 release 2.1", top_k=5, filters=SearchFilters(project="PROJ"))

    assert len(results) <= 5
    ids = [r["chunk_id"] for r in results]
    assert "a" in ids
    vector_store.vector_search.assert_called_once()
    vector_store.keyword_search.assert_called_once()


def test_extract_keyword_terms():
    search = HybridSearch(vector_store=MagicMock())
    terms = search._extract_keyword_terms('Find tests for PROJ-123 in release 2.1')
    assert "PROJ-123" in terms
