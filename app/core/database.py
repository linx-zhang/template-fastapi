from collections.abc import AsyncIterator
from uuid import uuid4

from fastapi import Request
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession, create_async_engine
from sqlalchemy.orm import DeclarativeBase
from sqlalchemy.pool import NullPool

from app.core.config import Settings


class Base(DeclarativeBase):
    pass


def create_runtime_engine(settings: Settings | None = None) -> AsyncEngine:
    """PgBouncer already pools connections. Disable asyncpg prepared-statement caches."""
    settings = settings or Settings()
    return create_async_engine(
        settings.database_url.update_query_dict({"prepared_statement_cache_size": "0"}),
        poolclass=NullPool,
        connect_args={
            "statement_cache_size": 0,
            "prepared_statement_name_func": lambda: f"__asyncpg_{uuid4()}__",
        },
    )


async def get_session(request: Request) -> AsyncIterator[AsyncSession]:
    async with request.app.state.sessions() as session:
        yield session
