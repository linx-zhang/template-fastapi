from arq import create_pool
from arq.connections import RedisSettings
from arq.worker import Worker

from app.core.config import Settings
from app.worker import ping


async def test_worker_consumes_ping_once():
    settings = Settings()
    redis = await create_pool(RedisSettings.from_dsn(settings.queue_url))
    try:
        job = await redis.enqueue_job("ping")
        worker = Worker(
            functions=[ping],
            redis_settings=RedisSettings.from_dsn(settings.queue_url),
            burst=True,
            poll_delay=0.1,
            handle_signals=False,
        )
        await worker.async_run()
        assert await job.result(timeout=5) == "pong"
        assert await job.result(timeout=5) == "pong"
    finally:
        await redis.aclose()
