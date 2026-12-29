"""Application settings loaded from environment variables."""
from __future__ import annotations

import base64
import hashlib
import secrets
from functools import lru_cache
from pathlib import Path
from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_DIR = Path(__file__).resolve().parents[2]
DEFAULT_DB_PATH = (BACKEND_DIR / "zhar_seo.db").as_posix()


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=str(BACKEND_DIR / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    APP_ENV: str = "development"
    APP_NAME: str = "ZHAR SEO Management Platform"
    API_PREFIX: str = "/api/v1"
    DATABASE_URL: str = f"sqlite:///{DEFAULT_DB_PATH}"

    JWT_SECRET_KEY: str = "zhar-dev-secret-change-in-production-9f8e7d6c5b4a3210"
    JWT_ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 120
    REFRESH_TOKEN_EXPIRE_DAYS: int = 7

    CREDENTIALS_ENCRYPTION_KEY: str = ""
    CORS_ORIGINS: str = "http://localhost:5173,http://127.0.0.1:5173,http://localhost:5174,http://127.0.0.1:5174,http://localhost:4173,http://127.0.0.1:4173"
    ALLOW_LIVE_CONNECTOR_HTTP: bool = True
    AUTO_SEED_DEMO_DATA: bool = False
    UPLOAD_DIR: str = str(BACKEND_DIR / "uploads")

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.CORS_ORIGINS.split(",") if o.strip()]

    @property
    def fernet_key(self) -> bytes:
        if self.CREDENTIALS_ENCRYPTION_KEY:
            return self.CREDENTIALS_ENCRYPTION_KEY.encode("utf-8")
        digest = hashlib.sha256(f"fernet:{self.JWT_SECRET_KEY}".encode("utf-8")).digest()
        return base64.urlsafe_b64encode(digest)

    @property
    def is_sqlite(self) -> bool:
        return self.DATABASE_URL.startswith("sqlite")


@lru_cache
def get_settings() -> Settings:
    settings = Settings()
    Path(settings.UPLOAD_DIR).mkdir(parents=True, exist_ok=True)
    return settings


def generate_token_hex(length: int = 32) -> str:
    return secrets.token_hex(length)
