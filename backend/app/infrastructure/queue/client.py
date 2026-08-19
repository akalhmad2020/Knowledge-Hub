from arq import create_pool
from arq.connections import ArqRedis, RedisSettings

from app.core.config import get_settings


async def create_queue_pool() -> ArqRedis:
    """
    Create an ARQ Redis connection pool.
    """

    settings = get_settings()

    redis_settings = RedisSettings.from_dsn(
        settings.redis_url,
    )

    return await create_pool(
        redis_settings,
    )
