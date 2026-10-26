from functools import lru_cache
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file='.env', extra='ignore')
    database_url: str = 'sqlite:///./relay_dev.db'
    jwt_secret: str = 'dev-only-change-before-deploy-ensure-long-secret'
    access_token_minutes: int = 60
    redis_url: str = 'redis://localhost:6379/0'
    qdrant_url: str = 'http://localhost:6333'
    qdrant_collection: str = 'relay_chunks'
    ollama_url: str = 'http://localhost:11434'
    embedding_model: str = 'nomic-embed-text'
    max_upload_bytes: int = 5 * 1024 * 1024


@lru_cache
def get_settings() -> Settings:
    return Settings()
