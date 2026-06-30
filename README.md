# Knowledge & Traceability Platform

An AI-powered RAG system that connects PDFs, Word documents, Confluence pages, Jira stories, bugs, and test cases. Ask questions, map requirements to tests, identify coverage gaps, and generate release readiness summaries.

## Architecture

```
Documents (PDF/Word) ──┐
Confluence (REST API) ─┼──► Ingestion Pipeline ──► Chunking + Metadata ──► Qdrant
Jira (REST API/JQL) ───┘                              │
                                                       ▼
                                              Hybrid Search (vector + keyword)
                                                       │
                                                       ▼
                                              RAG + Services (traceability, gaps, release)
```

## Features

- **Multi-source ingestion**: PDF (Markdown markup), Word, Confluence, Jira (stories, bugs, test cases)
- **Rich metadata**: project, component, release, sprint, issue keys, permissions
- **Hybrid retrieval**: semantic vector search + keyword matching for Jira keys and release names
- **RAG answers** with citations (document, page, Confluence URL, Jira key)
- **QA workflows**: traceability mapping, gap analysis, test generation, release readiness
- **Incremental sync** for Confluence and Jira via `updated_date` cursors
- **RBAC** via `permission_group` metadata filtering
- **Audit logging** for queries, retrieved chunks, and responses

## Quick Start (Docker)

1. Copy environment file:

```bash
cp .env.example .env
```

2. Add your `OPENAI_API_KEY` and Atlassian credentials (optional for file-only ingestion).

3. Start services:

```bash
docker compose up --build
```

4. Open:
   - Frontend: http://localhost:3000
   - API docs: http://localhost:8000/docs
   - Qdrant: http://localhost:6333/dashboard

## Local Development

### Backend

```bash
cd backend
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp ../.env.example ../.env
uvicorn app.main:app --reload --port 8000
```

### Frontend

```bash
cd frontend
npm install
npm run dev
```

Visit http://localhost:5173 (proxies `/api` to backend).

### Qdrant

```bash
docker run -p 6333:6333 qdrant/qdrant:v1.12.1
```

## API Endpoints

| Method | Endpoint | Description |
|--------|----------|-------------|
| POST | `/api/v1/ingest/files` | Upload PDF/Word files |
| POST | `/api/v1/ingest/confluence` | Sync Confluence pages |
| POST | `/api/v1/ingest/jira` | Sync Jira issues via JQL |
| POST | `/api/v1/search` | Hybrid RAG search |
| POST | `/api/v1/qa/traceability` | Requirement → story → test mapping |
| POST | `/api/v1/qa/gap-analysis` | Test coverage gap analysis |
| POST | `/api/v1/qa/generate-tests` | Generate test cases from requirements |
| POST | `/api/v1/qa/release-readiness` | Release readiness summary |

### Example: Search

```bash
curl -X POST http://localhost:8000/api/v1/search \
  -H "Content-Type: application/json" \
  -H "X-Permission-Group: qa-team" \
  -d '{"query": "What tests cover PROJ-123?", "top_k": 5}'
```

### Example: Ingest Jira

```bash
curl -X POST http://localhost:8000/api/v1/ingest/jira \
  -H "Content-Type: application/json" \
  -d '{"project_keys": ["PROJ"], "issue_types": ["Story", "Bug", "Test"], "incremental": true}'
```

### Example: Gap Analysis

```bash
curl -X POST http://localhost:8000/api/v1/qa/gap-analysis \
  -H "Content-Type: application/json" \
  -d '{"release": "2.1", "project": "PROJ"}'
```

## Project Structure

```
backend/app/
  connectors/       # PDF, Word, Confluence, Jira loaders
  ingestion/        # Chunking, metadata, pipeline
  retrieval/        # Qdrant, hybrid search, RAG
  qa/               # Traceability, gaps, test gen, release readiness
  api/              # FastAPI routes
  security/         # Permission group validation
  logging/          # Audit logger

frontend/src/
  components/       # Search, citations, QA views
  services/         # API client
```

## Configuration

Key environment variables (see `.env.example`):

- `OPENAI_API_KEY` — embeddings and chat (mock embeddings used if empty)
- `ATLASSIAN_*` — Confluence/Jira sync
- `QDRANT_*` — vector store connection
- `ALLOWED_PERMISSION_GROUPS` — RBAC groups

Pass `X-Permission-Group` header on API requests for access control.

## Tests

```bash
cd backend
pytest tests/ -v
```

## Notes

- Without an OpenAI key, the system uses deterministic mock embeddings for local development.
- Confluence/Jira connectors require valid Atlassian API tokens.
- Incremental sync state is stored in `/tmp/qa_sync_state`.
- Audit logs are written to `/tmp/qa_audit/audit.log`.

## License

MIT
