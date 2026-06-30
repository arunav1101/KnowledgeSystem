from fastapi.testclient import TestClient


def test_health(client: TestClient):
    resp = client.get("/health")
    assert resp.status_code == 200
    assert resp.json()["status"] == "ok"


def test_root(client: TestClient):
    resp = client.get("/")
    assert resp.status_code == 200
    assert "api" in resp.json()


def test_search_endpoint(client: TestClient):
    resp = client.post(
        "/api/v1/search",
        json={"query": "login test coverage", "top_k": 3},
        headers={"X-Permission-Group": "qa-team"},
    )
    assert resp.status_code == 200
    data = resp.json()
    assert "answer" in data
    assert "citations" in data
    assert "query_id" in data


def test_search_rejects_invalid_permission_group(client: TestClient):
    resp = client.post(
        "/api/v1/search",
        json={"query": "test"},
        headers={"X-Permission-Group": "invalid-group"},
    )
    assert resp.status_code == 403


def test_gap_analysis_endpoint(client: TestClient):
    resp = client.post(
        "/api/v1/qa/gap-analysis",
        json={"release": "2.1", "project": "PROJ"},
        headers={"X-Permission-Group": "qa-team"},
    )
    assert resp.status_code == 200
    data = resp.json()
    assert "total_stories" in data
    assert "items" in data


def test_traceability_endpoint(client: TestClient):
    resp = client.post(
        "/api/v1/qa/traceability",
        json={"query": "REQ-001 user login"},
        headers={"X-Permission-Group": "qa-team"},
    )
    assert resp.status_code == 200
    data = resp.json()
    assert "stories" in data
    assert "gaps" in data


def test_generate_tests_endpoint(client: TestClient):
    resp = client.post(
        "/api/v1/qa/generate-tests",
        json={"requirement_text": "User must reset password via email", "count": 3},
        headers={"X-Permission-Group": "qa-team"},
    )
    assert resp.status_code == 200
    data = resp.json()
    assert len(data["test_cases"]) > 0


def test_release_readiness_endpoint(client: TestClient):
    resp = client.post(
        "/api/v1/qa/release-readiness",
        json={"release": "2.1", "project": "PROJ"},
        headers={"X-Permission-Group": "qa-team"},
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["release"] == "2.1"
    assert "readiness_score" in data
