"""Centralized application configuration loaded from environment variables."""

from functools import lru_cache
from pathlib import Path
from pydantic_settings import BaseSettings, SettingsConfigDict


PROJECT_ROOT = Path(__file__).resolve().parent.parent


class Settings(BaseSettings):
    """Typed application settings backed by .env and environment variables."""

    model_config = SettingsConfigDict(
        env_file=str(PROJECT_ROOT / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # LLM
    llm_provider: str = "gemini"
    llm_model: str = "gemini-3.5-flash-lite"
    llm_fallback_models: str = "gemini-3.8-flash,gemini-4-hydrogen"
    llm_fallback_model: str = ""  # Legacy single-model fallback alias if set
    guardrail_model: str = "gemini-3.5-flash-lite"
    llm_rpm_limits: str = "gemini-3.5-flash-lite:12,gemini-3.8-flash:4,gemini-4-hydrogen:4"
    google_api_key: str = ""

    def get_fallback_models(self) -> list[str]:
        """Parse comma-separated LLM_FALLBACK_MODELS into an ordered list."""
        raw = self.llm_fallback_models.strip() or self.llm_fallback_model.strip()
        if not raw:
            return []
        return [m.strip() for m in raw.split(",") if m.strip()]

    def get_model_chain(self) -> list[str]:
        """Return deduplicated [primary, *fallbacks] model chain in priority order."""
        chain = [self.llm_model.strip(), *self.get_fallback_models()]
        return list(dict.fromkeys(m for m in chain if m))

    def get_rpm_limits(self) -> dict[str, int]:
        """Parse comma-separated model:rpm pairs from LLM_RPM_LIMITS."""
        limits: dict[str, int] = {}
        for item in self.llm_rpm_limits.split(","):
            item = item.strip()
            if ":" not in item:
                continue
            model, raw_rpm = item.rsplit(":", 1)
            try:
                rpm = int(raw_rpm.strip())
                if rpm > 0:
                    limits[model.strip()] = rpm
            except ValueError:
                continue
        return limits

    # RAG
    embedding_model: str = "BAAI/bge-small-en-v1.5"
    chroma_persist_dir: str = str(PROJECT_ROOT / "data" / "chroma_db")
    chroma_collection_name: str = "hr_it_policies"
    rag_similarity_threshold: float = 0.61
    rag_top_k: int = 4

    # Voice
    whisper_model_size: str = "base.en"
    whisper_compute_type: str = "int8"
    tts_provider: str = "edge"
    tts_voice: str = "en-US-AriaNeural"

    # PostgreSQL
    postgres_host: str = "localhost"
    postgres_port: int = 5435
    postgres_db: str = "helpdesk"
    postgres_admin_user: str = "helpdesk_admin"
    postgres_admin_password: str = ""
    postgres_reader_user: str = "helpdesk_reader"
    postgres_reader_password: str = ""
    postgres_writer_user: str = "helpdesk_ticket_writer"
    postgres_writer_password: str = ""

    # Audit logging
    audit_log_path: str = str(PROJECT_ROOT / "logs" / "guardrails_audit.jsonl")

    def build_dsn(self, role: str = "reader") -> str:
        """Build a PostgreSQL connection DSN for 'admin', 'reader', or 'writer'."""
        creds = {
            "admin": (self.postgres_admin_user, self.postgres_admin_password),
            "reader": (self.postgres_reader_user, self.postgres_reader_password),
            "writer": (self.postgres_writer_user, self.postgres_writer_password),
        }
        env_var_map = {
            "admin": "POSTGRES_ADMIN_PASSWORD",
            "reader": "POSTGRES_READER_PASSWORD",
            "writer": "POSTGRES_WRITER_PASSWORD",
        }
        if role not in creds:
            raise ValueError(f"Unknown DB role '{role}'. Expected one of {list(creds)}.")
        user, password = creds[role]
        if not password:
            raise ValueError(f"{env_var_map[role]} is not set. Configure it in .env.")
        return (
            f"postgresql://{user}:{password}"
            f"@{self.postgres_host}:{self.postgres_port}/{self.postgres_db}"
        )


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Return cached Settings instance."""
    return Settings()
