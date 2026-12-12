"""Application settings, read from environment variables (and `.env` locally).

Every value that differs between environments (local, test, dev, prod) lives
here, so the same container image runs everywhere (12-factor config).
"""

from pydantic import model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

INSECURE_DEFAULT_KEY = "insecure-local-dev-key-change-me"


class Settings(BaseSettings):
    app_name: str = "busplus"
    # local | test | dev | prod
    environment: str = "local"
    app_version: str = "dev"

    db_url: str = "postgresql+asyncpg://busplus:busplus@localhost:5432/busplus"
    db_pool_size: int = 5

    secret_key: str = INSECURE_DEFAULT_KEY
    access_token_expire_minutes: int = 300

    # /delays/report-with-time lets a client choose "now"; useful for load
    # generation and tests, but must be off in production.
    allow_backdated_reports: bool = True

    log_level: str = "INFO"
    log_json: bool = True

    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    @model_validator(mode="after")
    def _require_real_secret_outside_local(self):
        if self.environment in {"dev", "prod"}:
            if self.secret_key == INSECURE_DEFAULT_KEY or len(self.secret_key) < 32:
                raise ValueError(
                    "SECRET_KEY must be set to a random value of at least 32 characters "
                    f"when ENVIRONMENT={self.environment}"
                )
        return self


settings = Settings()
