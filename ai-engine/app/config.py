from pathlib import Path

from pydantic import Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


BASE_DIR = Path(__file__).resolve().parent.parent


class Settings(BaseSettings):
    google_api_key: SecretStr = SecretStr("")
    gemini_model: str = "gemini-3.5-flash-lite"
    api_host: str = "127.0.0.1"
    api_port: int = 8000
    netsentinel_remediation_enabled: bool = False
    monitor_interval_seconds: int = 30
    reports_directory: Path = Field(
        default=BASE_DIR / "reports",
        validation_alias="NETSENTINEL_REPORTS_DIR",
    )
    prometheus_url: str = "http://localhost:9090"
    loki_url: str = "http://localhost:3100"
    tempo_url: str = "http://localhost:3200"


    model_config = SettingsConfigDict(
        env_file=BASE_DIR / ".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )


settings = Settings()
