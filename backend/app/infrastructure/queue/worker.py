from arq.connections import RedisSettings

from app.core.config import get_settings


async def test_job(ctx, message: str) -> str:
    print(f"[ARQ] Job executed: {message}")

    return f"processed: {message}"


settings = get_settings()


class WorkerSettings:
    functions = [
        test_job,
    ]

    redis_settings = RedisSettings.from_dsn(
        settings.redis_url,
    )

    job_timeout = 300
    max_jobs = 2