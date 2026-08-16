from uuid import uuid4

from app.infrastructure.database.session import AsyncSessionLocal
from app.modules.users.models import User
from app.modules.users.repository import UserRepository


async def test_create_and_get_user_by_id():
    async with AsyncSessionLocal() as session:
        repository = UserRepository(session)

        user = User(
            id=uuid4(),
            email=f"user-{uuid4().hex[:8]}@example.com",
            password_hash="hashed-password",
            is_active=True,
        )

        created = await repository.create(user)
        await session.commit()

        result = await repository.get_by_id(created.id)

        assert result is not None
        assert result.id == created.id
        assert result.email == created.email
        assert result.is_active is True


async def test_get_user_by_email():
    async with AsyncSessionLocal() as session:
        repository = UserRepository(session)

        email = f"user-{uuid4().hex[:8]}@example.com"

        user = User(
            id=uuid4(),
            email=email,
            password_hash="hashed-password",
            is_active=True,
        )

        await repository.create(user)
        await session.commit()

        result = await repository.get_by_email(email)

        assert result is not None
        assert result.id == user.id
        assert result.email == email


async def test_get_user_by_email_returns_none_for_unknown_email():
    async with AsyncSessionLocal() as session:
        repository = UserRepository(session)

        result = await repository.get_by_email(f"unknown-{uuid4().hex[:8]}@example.com")

        assert result is None


async def test_get_user_by_id_returns_none_for_unknown_user():
    async with AsyncSessionLocal() as session:
        repository = UserRepository(session)

        result = await repository.get_by_id(uuid4())

        assert result is None


async def test_get_user_by_email_ignores_soft_deleted_user():
    async with AsyncSessionLocal() as session:
        repository = UserRepository(session)

        email = f"deleted-{uuid4().hex[:8]}@example.com"

        from datetime import UTC, datetime

        user = User(
            id=uuid4(),
            email=email,
            password_hash="hashed-password",
            is_active=True,
            deleted_at=datetime.now(UTC),
        )

        await repository.create(user)
        await session.commit()

        result = await repository.get_by_email(email)

        assert result is None
