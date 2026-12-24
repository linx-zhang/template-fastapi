import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app.core.config import Settings
from app.core.database import get_session
from app.main import app


@pytest.fixture
async def client():
    async with (
        app.router.lifespan_context(app),
        AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as http,
    ):
        yield http


@pytest.fixture
async def sessions():
    # Service commits release savepoints; the outer transaction never commits test rows.
    engine = create_async_engine(Settings().database_url)
    try:
        async with engine.connect() as connection:
            transaction = await connection.begin()
            factory = async_sessionmaker(
                connection, expire_on_commit=False, join_transaction_mode="create_savepoint"
            )

            async def override():
                async with factory() as session:
                    yield session

            app.dependency_overrides[get_session] = override
            try:
                yield factory
            finally:
                del app.dependency_overrides[get_session]
                await transaction.rollback()
    finally:
        await engine.dispose()
