from arq.connections import RedisSettings
from arq.cron import cron
from sqlalchemy.ext.asyncio import async_sessionmaker

from app.core.config import Settings
from app.core.database import create_runtime_engine
from app.modules.assets.services import cleanup_assets

settings = Settings()


async def ping(ctx: dict) -> str:
    """Side-effect-free queue probe; feature tasks belong in their modules."""
    return "pong"


async def cleanup_storage(ctx: dict) -> dict[str, int]:
    engine = create_runtime_engine(settings)
    factory = async_sessionmaker(engine, expire_on_commit=False)
    try:
        async with factory() as session:
            return await cleanup_assets(session)
    finally:
        await engine.dispose()


class WorkerSettings:
    redis_settings = RedisSettings.from_dsn(settings.queue_url)
    functions = (ping, cleanup_storage)
    cron_jobs = (cron(cleanup_storage, minute={0}),)
    job_timeout = 30
    max_tries = 3
