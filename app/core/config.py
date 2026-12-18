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
    classification_model: str = "qwen2.5:3b"
    response_model: str = "gemma2:2b"
    groundedness_model: str = "qwen2.5:3b"
    classification_fallback_model: str = "gemma2:2b"
    response_fallback_model: str = "qwen2.5:3b"
    groundedness_fallback_model: str = "gemma2:2b"
    
    max_upload_bytes: int = 5 * 1024 * 1024
    
    llm_timeout_seconds: float = 240.0
    llm_connect_timeout_seconds: float = 5.0
    
    llm_max_attempts: int = 3
    llm_retry_base_delay_seconds: float = 1.0
    llm_retry_max_delay_seconds: float = 8.0
    llm_retry_jitter_seconds: float = 0.5
    
    llm_circuit_failure_threshold: int = 3
    llm_circuit_recovery_seconds: float = 30.0


@lru_cache
def get_settings() -> Settings:
    return Settings()
