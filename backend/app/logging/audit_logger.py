"""Audit logging for queries, retrieved sources, and responses."""

from __future__ import annotations

from __future__ import annotations

import json
import logging
from datetime import datetime
from pathlib import Path
from typing import Any, Optional

from app.models.schemas import AuditLogEntry

logger = logging.getLogger("audit")
AUDIT_LOG_PATH = Path("/tmp/qa_audit/audit.log")


class AuditLogger:
    def __init__(self, log_path: Path | None = None):
        self.log_path = log_path or AUDIT_LOG_PATH
        self.log_path.parent.mkdir(parents=True, exist_ok=True)

    def log_query(
        self,
        query_id: str,
        endpoint: str,
        query: str | None = None,
        filters: Optional[dict[str, Any]] = None,
        retrieved_chunk_ids: list[str] | None = None,
        response_summary: str | None = None,
        user_id: str | None = None,
    ) -> AuditLogEntry:
        entry = AuditLogEntry(
            query_id=query_id,
            user_id=user_id,
            endpoint=endpoint,
            query=query,
            filters=filters,
            retrieved_chunk_ids=retrieved_chunk_ids or [],
            response_summary=response_summary,
            timestamp=datetime.utcnow(),
        )
        line = entry.model_dump_json()
        logger.info(line)
        with self.log_path.open("a", encoding="utf-8") as f:
            f.write(line + "\n")
        return entry

    def read_recent(self, limit: int = 50) -> list[dict[str, Any]]:
        if not self.log_path.exists():
            return []
        lines = self.log_path.read_text(encoding="utf-8").strip().splitlines()
        recent = lines[-limit:]
        return [json.loads(line) for line in recent if line.strip()]
