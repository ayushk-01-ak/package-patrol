from functools import lru_cache
from pathlib import Path
from pydantic_settings import BaseSettings, SettingsConfigDict


PROJECT_ROOT = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_prefix="PACKAGE_PATROL_",
        env_file=str(PROJECT_ROOT / ".env"),
        extra="ignore",
    )

    env: str = "development"
    host: str = "127.0.0.1"
    port: int = 8000
    database: Path = PROJECT_ROOT / "data" / "package_patrol.db"
    sandbox_runtime: str = "docker"
    execution_timeout_seconds: int = 300
    max_output_chars: int = 200_000
    max_attempts: int = 3
    repeated_error_threshold: int = 2
    cpu_limit: float = 1.0
    memory_limit_mb: int = 512
    pids_limit: int = 128
    official_registry_url: str = "https://pypi.org/pypi"

    def validate_security_settings(self) -> None:
        if not self.database.is_absolute():
            self.database = (PROJECT_ROOT / self.database).resolve()
        if self.max_attempts < 1:
            raise ValueError("PACKAGE_PATROL_MAX_ATTEMPTS must be at least 1")
        if self.repeated_error_threshold < 2:
            raise ValueError("PACKAGE_PATROL_REPEATED_ERROR_THRESHOLD must be at least 2")
        if self.execution_timeout_seconds < 1:
            raise ValueError("PACKAGE_PATROL_EXECUTION_TIMEOUT_SECONDS must be at least 1")
        if self.sandbox_runtime.lower() != "docker":
            raise ValueError("Only the Docker sandbox runtime is supported")


@lru_cache
def get_settings() -> Settings:
    settings = Settings()
    settings.validate_security_settings()
    return settings
