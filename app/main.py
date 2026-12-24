import asyncio
import logging
from contextlib import asynccontextmanager
from uuid import uuid4

from arq import create_pool
from arq.connections import RedisSettings
from asyncpg import PostgresError
from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from pythonjsonlogger.json import JsonFormatter
from redis.asyncio import Redis
from redis.exceptions import RedisError
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import async_sessionmaker

from app.core.config import Settings
from app.core.database import create_runtime_engine
from app.core.errors import install_error_handlers
from app.core.http import OutboundHttp
from app.core.openapi import install_openapi
from app.core.storage import bucket_ready
from app.modules.accounts.router import router as auth_router
from app.modules.assets.router import router as assets_router
from app.modules.notes.router import router as notes_router

logger = logging.getLogger("app")


@asynccontextmanager
async def lifespan(app: FastAPI):
    handler = logging.StreamHandler()
    handler.setFormatter(JsonFormatter("%(asctime)s %(levelname)s %(message)s"))
    logger.addHandler(handler)
    logger.setLevel(logging.INFO)
    settings = Settings()
    engine = create_runtime_engine(settings)
    app.state.sessions = async_sessionmaker(engine, expire_on_commit=False)
    app.state.cache = Redis.from_url(settings.redis_cache_url, socket_connect_timeout=3)
    app.state.sessions_store = Redis.from_url(settings.redis_session_url, socket_connect_timeout=3)
    app.state.http = OutboundHttp(settings)
    app.state.queue = await create_pool(RedisSettings.from_dsn(settings.queue_url))
    try:
        yield
    finally:
        logger.removeHandler(handler)
        await app.state.queue.aclose()
        await app.state.http.aclose()
        await app.state.cache.aclose()
        await app.state.sessions_store.aclose()
        await engine.dispose()


app = FastAPI(lifespan=lifespan)
install_error_handlers(app)
install_openapi(app)
app.include_router(auth_router, prefix="/api/v1")
app.include_router(notes_router, prefix="/api/v1")
app.include_router(assets_router, prefix="/api/v1")

settings = Settings()
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["Content-Type", "X-CSRF-Token", "X-Request-ID"],
    expose_headers=["X-Request-ID"],
)


@app.middleware("http")
async def log_request(request: Request, call_next):
    request.state.request_id = uuid4().hex
    response = await call_next(request)
    response.headers["X-Request-ID"] = request.state.request_id
    logger.info(
        "request",
        extra={
            "request_id": request.state.request_id,
            "method": request.method,
            "path": request.url.path,
            "status": response.status_code,
        },
    )
    return response


@app.get("/health/live")
async def live():
    return {"status": "ok"}


@app.get("/health/ready")
async def ready(request: Request):
    try:
        async with asyncio.timeout(3), request.app.state.sessions() as session:
            await session.execute(text("SELECT 1"))
    except (SQLAlchemyError, PostgresError, OSError) as exc:
        raise HTTPException(status_code=503, detail="Database unavailable") from exc
    try:
        async with asyncio.timeout(3):
            await request.app.state.cache.ping()
    except (RedisError, OSError, TimeoutError) as exc:
        raise HTTPException(status_code=503, detail="Cache unavailable") from exc
    try:
        async with asyncio.timeout(3):
            await request.app.state.queue.ping()
    except (RedisError, OSError, TimeoutError) as exc:
        raise HTTPException(status_code=503, detail="Queue unavailable") from exc
    try:
        async with asyncio.timeout(3):
            await asyncio.to_thread(bucket_ready, Settings())
    except Exception as exc:
        raise HTTPException(status_code=503, detail="Storage unavailable") from exc
    return {"status": "ready"}
