from uuid import uuid4

import pytest

from app.infrastructure.database.session import AsyncSessionLocal
from app.modules.users.service import UserService


async def test_create_user():
    async with AsyncSessionLocal() as session:
        service = UserService(session)

        email = f"user-{uuid4().hex[:8]}@example.com"
        password = "StrongPassword123!"

        user = await service.create_user(
            email=email,
            password=password,
        )

        assert user.id is not None
        assert user.email == email
        assert user.is_active is True
        assert user.password_hash != password


async def test_create_user_rejects_duplicate_email():
    async with AsyncSessionLocal() as session:
        service = UserService(session)

        email = f"duplicate-{uuid4().hex[:8]}@example.com"

        await service.create_user(
            email=email,
            password="StrongPassword123!",
        )

        with pytest.raises(
            ValueError,
            match="already exists",
        ):
            await service.create_user(
                email=email,
                password="AnotherPassword123!",
            )


async def test_get_user_by_email():
    async with AsyncSessionLocal() as session:
        service = UserService(session)

        email = f"lookup-{uuid4().hex[:8]}@example.com"

        user = await service.create_user(
            email=email,
            password="StrongPassword123!",
        )

        result = await service.get_user_by_email(email)

        assert result is not None
        assert result.id == user.id
        assert result.email == email


async def test_get_user_by_email_returns_none_for_unknown_email():
    async with AsyncSessionLocal() as session:
        service = UserService(session)

        result = await service.get_user_by_email(
            f"unknown-{uuid4().hex[:8]}@example.com"
        )

        assert result is None


async def test_get_user_by_id():
    async with AsyncSessionLocal() as session:
        service = UserService(session)

        email = f"id-{uuid4().hex[:8]}@example.com"

        user = await service.create_user(
            email=email,
            password="StrongPassword123!",
        )

        result = await service.get_user_by_id(user.id)

        assert result is not None
        assert result.id == user.id
        assert result.email == email


async def test_get_user_by_id_returns_none_for_unknown_user():
    async with AsyncSessionLocal() as session:
        service = UserService(session)

        result = await service.get_user_by_id(uuid4())

        assert result is None