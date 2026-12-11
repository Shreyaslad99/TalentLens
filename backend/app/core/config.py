from typing import List
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application settings loaded from environment variables and .env."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    DATABASE_URL: str = "sqlite:///./test.db"
    SECRET_KEY: str = "change_me_to_a_secret_key"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 30

    ALLOWED_ORIGINS: List[str] = [
        "http://localhost:3000",
        "http://127.0.0.1:8000",
        "http://localhost:8000",
        "http://localhost:5173",
    ]

    ADMIN_EMAIL: str = "admin123"
    ADMIN_PASSWORD: str = "admin123"

    # Scoring configuration
    SCORER_BACKEND: str = "sbert"
    MODEL_TIER: str = "light"

    SBERT_EMBEDDING_MODEL: str = "BAAI/bge-base-en-v1.5"
    SBERT_RERANKER_MODEL: str = "BAAI/bge-reranker-base"

    SEMANTIC_WEIGHT: float = 0.6
    SKILL_WEIGHT: float = 0.4

    MUST_HAVE_WEIGHT: float = 2.0
    NICE_TO_HAVE_WEIGHT: float = 1.0

    STRONG_THRESHOLD: float = 0.60
    PARTIAL_THRESHOLD: float = 0.35

    # NER and safety
    NER_ENABLED: bool = False
    NER_MODEL_NAME: str = "dslim/bert-base-NER"

    RETENTION_DAYS: int = 180
    SELF_CHECK_LIMIT_PER_HOUR: int = 10
    LOGIN_RATE_LIMIT_PER_MIN: int = 10

    CSRF_ENABLED: bool = True
    STUCK_PENDING_MINUTES: int = 10
    COOKIE_SECURE: bool = False


settings = Settings()