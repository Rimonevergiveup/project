"""
Configuration module for the Finder backend application.
Loads and validates settings from environment variables.
"""
from pydantic_settings import BaseSettings, SettingsConfigDict
from functools import lru_cache

class Settings(BaseSettings):
    """
    App-wide configurations and environment variables loader.
    """
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore"
    )

    # App basic info
    APP_NAME: str = "FinderBackend"
    APP_ENV: str = "development"
    DEBUG: bool = True
    HOST: str = "0.0.0.0"
    PORT: int = 8000

    # CORS
    # Comma-separated list of allowed origins for the API. Kept intentionally
    # permissive for local Flutter Web development (any localhost port) while
    # avoiding the unsafe "*" + credentials combination.
    CORS_ALLOW_ORIGINS: str = ""
    CORS_ALLOW_ORIGIN_REGEX: str = r"^https?://(localhost|127\.0\.0\.1)(:\d+)?$"

    # Security
    SECRET_KEY: str = "placeholder_secret_key"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60

    # Supabase
    SUPABASE_URL: str = "https://placeholder.supabase.co"
    SUPABASE_ANON_KEY: str = "placeholder_anon_key"
    SUPABASE_SERVICE_KEY: str = ""

    # Database
    DATABASE_URL: str = "postgresql://postgres:password@localhost:5432/postgres"

    # Cache
    REDIS_HOST: str = "localhost"
    REDIS_PORT: int = 6379
    REDIS_PASSWORD: str = ""
    REDIS_DB: int = 0

    # AI Configurations
    DEEPFACE_MODEL_NAME: str = "ArcFace"
    FACE_DETECTOR_BACKEND: str = "retinaface"
    SENTENCE_BERT_MODEL: str = "all-MiniLM-L6-v2"
    PERSON_MATCH_THRESHOLD: float = 0.4
    DOCUMENT_MATCH_THRESHOLD: float = 0.2
    MATCHING_MAX_CANDIDATES: int = 100
    MATCHING_BATCH_SIZE: int = 20
    MATCHING_TASK_TIMEOUT: int = 120

    @property
    def supabase_key(self) -> str:
        """Prefer service key over anon key for backend operations."""
        return self.SUPABASE_SERVICE_KEY or self.SUPABASE_ANON_KEY


@lru_cache()
def get_settings() -> Settings:
    """
    Returns a cached instance of Settings.
    """
    # TODO: Log settings loading status
    return Settings()
