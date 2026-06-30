from functools import lru_cache
from typing import Literal

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    app_name: str = "Knowledge Platform"
    debug: bool = False
    api_prefix: str = "/api/v1"

    # OpenAI / Azure OpenAI
    openai_api_key: str = ""
    openai_api_base: str = "https://api.openai.com/v1"
    openai_embedding_model: str = "text-embedding-3-small"
    openai_chat_model: str = "gpt-4o-mini"
    azure_openai: bool = False
    azure_openai_api_version: str = "2024-02-01"

    # Qdrant
    qdrant_host: str = "localhost"
    qdrant_port: int = 6333
    qdrant_collection: str = "qa_knowledge"
    qdrant_api_key: str = ""

    # Atlassian
    atlassian_base_url: str = ""
    atlassian_email: str = ""
    atlassian_api_token: str = ""
    confluence_space_keys: str = ""
    jira_project_keys: str = ""

    # Security
    default_permission_group: str = "qa-team"
    allowed_permission_groups: str = "qa-team,engineering,admin"

    # Ingestion
    upload_dir: str = "/tmp/qa_uploads"
    chunk_size: int = 1000
    chunk_overlap: int = 150
    embedding_dimensions: int = 1536

    # RAG
    top_k: int = 10
    hybrid_keyword_weight: float = 0.4
    hybrid_vector_weight: float = 0.6

    @property
    def confluence_spaces(self) -> list[str]:
        return [s.strip() for s in self.confluence_space_keys.split(",") if s.strip()]

    @property
    def jira_projects(self) -> list[str]:
        return [p.strip() for p in self.jira_project_keys.split(",") if p.strip()]

    @property
    def permission_groups(self) -> list[str]:
        return [g.strip() for g in self.allowed_permission_groups.split(",") if g.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()
