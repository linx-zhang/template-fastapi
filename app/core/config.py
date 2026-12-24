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
    session_url: str | None = None
    session_secret: SecretStr
    cookie_secure: bool = False
    cors_allowed_origins: str = "http://127.0.0.1:5173,http://localhost:5173"
    session_ttl_seconds: int = 43200
    s3_endpoint_url: str = "http://127.0.0.1:19100"
    s3_public_endpoint_url: str | None = None
    s3_access_key: str
    s3_secret_key: SecretStr
    s3_bucket: str = "app"
    s3_region: str = "us-east-1"
    storage_user_quota_bytes: int = 104857600
    storage_max_file_bytes: int = 20971520
    storage_multipart_threshold: int = 5242880
    storage_part_size: int = 5242880
    storage_presign_expires: int = 600
    storage_allowed_content_types: str = (
        "image/jpeg,image/png,image/webp,image/gif,application/pdf,text/plain"
    )
    http_timeout_seconds: float = 10.0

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

    @property
    def redis_session_url(self) -> str:
        return self.session_url or f"redis://127.0.0.1:{self.redis_port}/2"

    @property
    def cors_origins(self) -> list[str]:
        return [item.strip() for item in self.cors_allowed_origins.split(",") if item.strip()]

    @property
    def public_s3_endpoint(self) -> str:
        return self.s3_public_endpoint_url or self.s3_endpoint_url

    @property
    def allowed_content_types(self) -> set[str]:
        return {
            item.strip() for item in self.storage_allowed_content_types.split(",") if item.strip()
        }
