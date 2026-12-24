from arq.connections import RedisSettings

from app.core.config import Settings

settings = Settings()


async def ping(ctx: dict) -> str:
    """Side-effect-free queue probe; feature tasks belong in their modules."""
    return "pong"


class WorkerSettings:
    redis_settings = RedisSettings.from_dsn(
        settings.redis_url or f"redis://127.0.0.1:{settings.redis_port}/0"
    )
    functions = (ping,)
    job_timeout = 30
    max_tries = 3
