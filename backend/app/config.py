from __future__ import annotations

from pathlib import Path

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    app_name: str = "实时交易欺诈检测平台"
    api_prefix: str = "/api/v1"
    database_url: str = "sqlite:///./data/runtime/fraud_platform.sqlite3"
    redis_url: str = "redis://127.0.0.1:6379/0"
    artifact_dir: Path = Path("data/model_artifacts/hgt_cuda_20260502_v2")
    seed_on_startup: bool = True
    seed_limit: int = Field(default=5000, ge=1)
    low_threshold: float = 0.5
    high_threshold: float = 0.935583
    model_version: str = "hgt_cuda_20260502_v2"

    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")


def get_settings() -> Settings:
    return Settings()
