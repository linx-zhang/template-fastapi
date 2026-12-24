from pathlib import Path

from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy import URL


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=Path(__file__).resolve().parents[2] / ".env", extra="ignore"
    )
    postgres_host: str = "127.0.0.1"
    postgres_port: int = 15432
    postgres_user: str = "app"
    postgres_password: SecretStr
    postgres_db: str = "app"
    pgbouncer_port: int = 16432
    redis_port: int = 16379
    redis_url: str | None = None
    cache_url: str | None = None

    def _database_url(self, port: int) -> URL:
        return URL.create(
            "postgresql+asyncpg",
            username=self.postgres_user,
            password=self.postgres_password.get_secret_value(),
            host=self.postgres_host,
            port=port,
            database=self.postgres_db,
        )

    @property
    def database_url(self) -> URL:
        """Runtime URL. Application processes connect through PgBouncer."""
        return self._database_url(self.pgbouncer_port)

    @property
    def migration_database_url(self) -> URL:
        """Direct PostgreSQL URL for Alembic and tests that own a transaction."""
        return self._database_url(self.postgres_port)

    @property
    def queue_url(self) -> str:
        return self.redis_url or f"redis://127.0.0.1:{self.redis_port}/0"

    @property
    def redis_cache_url(self) -> str:
        return self.cache_url or f"redis://127.0.0.1:{self.redis_port}/1"
