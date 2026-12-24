from arq.connections import RedisSettings

from app.core.config import Settings

settings = Settings()


async def ping(ctx: dict) -> str:
    """Side-effect-free queue probe; feature tasks belong in their modules."""
    return "pong"


class WorkerSettings:
    redis_settings = RedisSettings.from_dsn(settings.queue_url)
    functions = (ping,)
    job_timeout = 30
    max_tries = 3
