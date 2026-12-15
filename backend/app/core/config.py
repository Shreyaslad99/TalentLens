from typing import List
from pydantic import model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application settings loaded from environment variables and .env."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    APP_ENV: str = "development"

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

    @model_validator(mode="after")
    def validate_production_security(self):
        environment = self.APP_ENV.strip().lower()

        if environment not in {"development", "test", "production"}:
            raise ValueError("Invalid APP_ENV")

        if environment == "production":
            if (
                len(self.SECRET_KEY) < 32
                or self.SECRET_KEY.strip().lower().startswith(
                    (
                        "change_me",
                        "changeme",
                        "replace_me",
                        "your_secret",
                        "your-secret",
                        "example",
                        "placeholder",
                    )
                )
                or len(set(self.SECRET_KEY)) < 12
            ):
                raise ValueError(
                    "Production requires a strong SECRET_KEY"
                )

            if (
                len(self.ADMIN_PASSWORD) < 12
                or self.ADMIN_PASSWORD.lower() in {
                    "admin123", "password123", "administrator",
                    "password1234", "admin12345678",
                    "changeme1234", "123456789012"
                }
            ):
                raise ValueError(
                    "Production requires a strong ADMIN_PASSWORD"
                )

            if self.ADMIN_EMAIL.strip().lower() == "admin123":
                raise ValueError(
                    "Production requires a non-default ADMIN_EMAIL"
                )

            if not self.COOKIE_SECURE:
                raise ValueError(
                    "Production requires COOKIE_SECURE=true"
                )

            if not self.CSRF_ENABLED:
                raise ValueError(
                    "Production requires CSRF protection"
                )

        return self


settings = Settings()