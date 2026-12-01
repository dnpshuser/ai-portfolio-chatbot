from functools import lru_cache
from pathlib import Path
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    gemini_api_key: str
    qdrant_url: str = ""
    qdrant_api_key: str = ""
    upstash_redis_rest_url: str = ""
    upstash_redis_rest_token: str = ""
    frontend_origin: str = "http://localhost:3000"
    local_data_dir: str = "./data"
    qdrant_collection: str = "portfolio_kb"

    embed_model: str = "gemini-embedding-001"
    llm_model: str = "gemini-3.5-flash-lite"

    @property
    def data_path(self) -> Path:
        return Path(self.local_data_dir)

    @property
    def has_upstash(self) -> bool:
        return bool(
            self.upstash_redis_rest_url.strip() and self.upstash_redis_rest_token.strip()
        )


@lru_cache
def get_settings() -> Settings:
    return Settings()