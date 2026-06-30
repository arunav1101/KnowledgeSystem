from pathlib import Path

from app.logging.audit_logger import AuditLogger


def test_audit_logger_writes_entry(tmp_path: Path):
    log_path = tmp_path / "audit.log"
    logger = AuditLogger(log_path=log_path)
    entry = logger.log_query(
        query_id="q-1",
        endpoint="/search",
        query="test query",
        retrieved_chunk_ids=["c1", "c2"],
        response_summary="answer text",
        user_id="user1",
    )
    assert entry.query_id == "q-1"
    assert log_path.exists()
    recent = logger.read_recent()
    assert len(recent) == 1
    assert recent[0]["endpoint"] == "/search"
