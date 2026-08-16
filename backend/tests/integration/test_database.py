from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.infrastructure.database.session import AsyncSessionLocal


async def test_database_connection():
    async with AsyncSessionLocal() as session:
        assert isinstance(session, AsyncSession)

        result = await session.execute(text("SELECT 1"))
        value = result.scalar_one()

        assert value == 1
