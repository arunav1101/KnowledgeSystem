"""Jira connector for stories, bugs, and test cases via REST API / JQL."""

from __future__ import annotations

import logging
from datetime import datetime
from typing import Any

import httpx

from app.config import Settings
from app.models.schemas import ChunkMetadata, DocumentChunk

logger = logging.getLogger(__name__)

ISSUE_TYPE_MAP = {
    "story": "jira_story",
    "bug": "jira_bug",
    "test": "jira_test",
    "test case": "jira_test",
}


class JiraConnector:
    def __init__(self, settings: Settings):
        self.settings = settings
        self.base_url = settings.atlassian_base_url.rstrip("/")
        self.auth = (settings.atlassian_email, settings.atlassian_api_token)

    def _client(self) -> httpx.Client:
        return httpx.Client(auth=self.auth, timeout=60.0)

    def build_jql(
        self,
        project_keys: list[str] | None = None,
        issue_types: list[str] | None = None,
        since: datetime | None = None,
        custom_jql: str | None = None,
    ) -> str:
        if custom_jql:
            return custom_jql
        projects = project_keys or self.settings.jira_projects
        clauses: list[str] = []
        if projects:
            clauses.append(f"project in ({','.join(projects)})")
        if issue_types:
            types = ", ".join(f'"{t}"' for t in issue_types)
            clauses.append(f"issuetype in ({types})")
        if since:
            clauses.append(f'updated >= "{since.strftime("%Y-%m-%d")}"')
        return " AND ".join(clauses) if clauses else "ORDER BY updated DESC"

    def search_issues(
        self,
        jql: str,
        max_results: int = 100,
    ) -> list[dict[str, Any]]:
        issues: list[dict[str, Any]] = []
        start_at = 0

        with self._client() as client:
            while True:
                resp = client.get(
                    f"{self.base_url}/rest/api/3/search",
                    params={
                        "jql": jql,
                        "startAt": start_at,
                        "maxResults": min(50, max_results - start_at),
                        "fields": (
                            "summary,description,issuetype,project,components,labels,"
                            "assignee,reporter,created,updated,fixVersions,sprint,customfield_10014"
                        ),
                    },
                )
                resp.raise_for_status()
                data = resp.json()
                batch = data.get("issues", [])
                issues.extend(batch)
                if start_at + len(batch) >= data.get("total", 0) or len(issues) >= max_results:
                    break
                start_at += len(batch)

        return issues

    def issues_to_chunks(
        self,
        issues: list[dict[str, Any]],
        permission_group: str = "qa-team",
    ) -> list[DocumentChunk]:
        chunks: list[DocumentChunk] = []
        for issue in issues:
            fields = issue.get("fields", {})
            key = issue.get("key", "")
            issue_type = (fields.get("issuetype", {}).get("name") or "").lower()
            source_type = ISSUE_TYPE_MAP.get(issue_type, "jira_story")

            summary = fields.get("summary", "")
            description = _adf_to_text(fields.get("description")) or ""
            comments = self._fetch_comments(key) if source_type == "jira_bug" else ""
            content = "\n\n".join(filter(None, [summary, description, comments]))

            components = [c.get("name", "") for c in fields.get("components", [])]
            fix_versions = [v.get("name", "") for v in fields.get("fixVersions", [])]
            sprint_field = fields.get("sprint") or fields.get("customfield_10014")
            sprint_name = _extract_sprint(sprint_field)
            labels = fields.get("labels", []) or []
            assignee = (fields.get("assignee") or {}).get("displayName")
            created = _parse_dt(fields.get("created"))
            updated = _parse_dt(fields.get("updated"))
            project_key = (fields.get("project") or {}).get("key", "")
            url = f"{self.base_url}/browse/{key}"

            test_case_id = key if source_type == "jira_test" else None
            chunk_id = f"jira-{key}"

            metadata = ChunkMetadata(
                source_type=source_type,  # type: ignore[arg-type]
                source_name=key,
                document_id=key,
                issue_key=key,
                test_case_id=test_case_id,
                title=summary,
                project=project_key,
                component=components[0] if components else None,
                release=fix_versions[0] if fix_versions else None,
                sprint=sprint_name,
                labels=labels,
                owner=assignee,
                created_date=created,
                updated_date=updated,
                url=url,
                permission_group=permission_group,
            )
            chunks.append(DocumentChunk(chunk_id=chunk_id, content=content or summary, metadata=metadata))
        return chunks

    def _fetch_comments(self, issue_key: str) -> str:
        try:
            with self._client() as client:
                resp = client.get(
                    f"{self.base_url}/rest/api/3/issue/{issue_key}/comment",
                    params={"maxResults": 20},
                )
                resp.raise_for_status()
                comments = resp.json().get("comments", [])
                return "\n".join(_adf_to_text(c.get("body")) for c in comments if c.get("body"))
        except Exception as exc:
            logger.warning("Failed to fetch comments for %s: %s", issue_key, exc)
            return ""


def _adf_to_text(node: Any) -> str:
    if node is None:
        return ""
    if isinstance(node, str):
        return node
    if isinstance(node, dict):
        if node.get("type") == "text":
            return node.get("text", "")
        parts = [_adf_to_text(child) for child in node.get("content", [])]
        return " ".join(p for p in parts if p)
    if isinstance(node, list):
        return " ".join(_adf_to_text(item) for item in node)
    return ""


def _parse_dt(value: str | None) -> datetime | None:
    if not value:
        return None
    try:
        return datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return None


def _extract_sprint(sprint_field: Any) -> str | None:
    if isinstance(sprint_field, list) and sprint_field:
        last = sprint_field[-1]
        if isinstance(last, dict):
            return last.get("name")
        if isinstance(last, str):
            import re

            match = re.search(r"name=([^,\]]+)", last)
            return match.group(1) if match else None
    if isinstance(sprint_field, dict):
        return sprint_field.get("name")
    return None
