from __future__ import annotations

from pydantic import AnyHttpUrl
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    app_name: str = "AI Meeting Intelligence System"
    env: str = "dev"

    backend_cors_origins: str = "http://localhost:3000"

    mongodb_uri: str = "mongodb://localhost:27017"
    mongodb_db: str = "aimis"

    chroma_persist_dir: str = "./storage/chroma"
    chroma_collection: str = "meeting_transcripts"

    uploads_dir: str = "./storage/uploads"

    # LLM providers
    # - OpenAI-compatible: set LLM_API_KEY (+ optional base/model)
    # - Gemini: set GEMINI_API_KEY (+ optional model)
    llm_api_key: str | None = None
    llm_base_url: AnyHttpUrl = "https://api.openai.com/v1"
    llm_model: str = "gpt-4o-mini"

    gemini_api_key: str | None = None
    gemini_model: str = "gemini-1.5-flash"

    whisper_model: str = "base"

    def cors_origins_list(self) -> list[str]:
        return [o.strip() for o in self.backend_cors_origins.split(",") if o.strip()]


settings = Settings()

