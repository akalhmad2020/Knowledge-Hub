import asyncio

from app.infrastructure.queue.client import create_queue_pool


async def main() -> None:
    pool = await create_queue_pool()

    job = await pool.enqueue_job(
        "test_job",
        "KnowledgeHub Queue Test",
    )

    print(f"Job ID: {job.job_id}")

    await pool.close()


if __name__ == "__main__":
    asyncio.run(main())