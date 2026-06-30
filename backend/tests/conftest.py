"""Shared test fixtures with mocked vector store."""

from unittest.mock import MagicMock, patch

import pytest
from fastapi.testclient import TestClient

from app.main import app

VECTOR_STORE_TARGETS = [
    "app.retrieval.vector_store.VectorStore",
    "app.retrieval.hybrid_search.VectorStore",
    "app.ingestion.pipeline.VectorStore",
    "app.qa.gap_analysis.VectorStore",
    "app.qa.release_readiness.VectorStore",
]


@pytest.fixture
def mock_vector_store():
    store = MagicMock()
    store.vector_search.return_value = []
    store.keyword_search.return_value = []
    store.scroll_by_metadata.return_value = []
    store.embed_texts.return_value = [[0.1] * 1536]
    store.ensure_collection.return_value = None
    return store


@pytest.fixture
def client(mock_vector_store):
    patches = [patch(target, return_value=mock_vector_store) for target in VECTOR_STORE_TARGETS]
    for p in patches:
        p.start()
    try:
        yield TestClient(app)
    finally:
        for p in reversed(patches):
            p.stop()
