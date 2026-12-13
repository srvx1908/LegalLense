from pathlib import Path
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")
    # SQLite keeps local development self-contained. Switch this to PostgreSQL
    # through DATABASE_URL when deploying the production stack.
    database_url: str = "sqlite:///./legallens.db"
    jwt_secret: str = "change-me-before-production-legallens-secret-key-2026"
    access_token_expire_minutes: int = 120
    chroma_host: str = "localhost"
    chroma_port: int = 8001
    chroma_mode: str = "persistent"  # 'persistent' for local file storage, 'http' for remote server
    chroma_persist_directory: str = "chroma_db"
    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173,http://localhost:3000,http://127.0.0.1:3000"
    upload_directory: str = "uploads"
    max_file_size_mb: int = 50
    gemini_api_key: str | None = None
    gemini_model: str = "gemini-3.5-flash-lite"
    huggingface_summarizer_model: str | None = None

    @property
    def upload_path(self) -> Path:
        path = Path(self.upload_directory)
        path.mkdir(parents=True, exist_ok=True)
        return path


settings = Settings()
