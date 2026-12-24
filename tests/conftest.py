from uuid import uuid4

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import async_sessionmaker

from app.core.config import Settings
from app.core.database import create_runtime_engine, get_session
from app.main import app
from app.modules.accounts.services import create_user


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
    engine = create_runtime_engine(Settings())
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


async def login(client: AsyncClient, username: str, password: str) -> str:
    csrf = await client.get("/api/v1/auth/csrf")
    token = csrf.json()["csrf_token"]
    response = await client.post(
        "/api/v1/auth/login",
        json={"username": username, "password": password},
        headers={"X-CSRF-Token": token},
    )
    assert response.status_code == 200
    return token


@pytest.fixture
async def auth_client(client, sessions):
    username = f"user-{uuid4().hex[:10]}"
    async with sessions() as session:
        user = await create_user(session, username, "correct-horse")
    token = await login(client, username, "correct-horse")
    client.headers["X-CSRF-Token"] = token
    client.user_id = user.id
    return client
