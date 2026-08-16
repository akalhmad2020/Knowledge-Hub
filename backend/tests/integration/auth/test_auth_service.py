from uuid import uuid4

import pytest

from app.infrastructure.database.session import AsyncSessionLocal
from app.modules.auth.service import AuthService
from app.modules.users.service import UserService


@pytest.mark.asyncio
async def test_register_user():
    async with AsyncSessionLocal() as session:
        user_service = UserService(session)
        auth_service = AuthService(user_service)

        email = f"register-{uuid4().hex[:8]}@example.com"
        password = "StrongPassword123!"

        user = await auth_service.register(
            email=email,
            password=password,
        )

        assert user.id is not None
        assert user.email == email
        assert user.is_active is True
        assert user.password_hash != password


@pytest.mark.asyncio
async def test_register_user_hashes_password():
    async with AsyncSessionLocal() as session:
        user_service = UserService(session)
        auth_service = AuthService(user_service)

        password = "StrongPassword123!"

        user = await auth_service.register(
            email=f"hash-{uuid4().hex[:8]}@example.com",
            password=password,
        )

        assert user.password_hash != password


@pytest.mark.asyncio
async def test_register_rejects_duplicate_email():
    async with AsyncSessionLocal() as session:
        user_service = UserService(session)
        auth_service = AuthService(user_service)

        email = f"duplicate-{uuid4().hex[:8]}@example.com"

        await auth_service.register(
            email=email,
            password="StrongPassword123!",
        )

        with pytest.raises(
            ValueError,
            match="already exists",
        ):
            await auth_service.register(
                email=email,
                password="AnotherPassword123!",
            )


@pytest.mark.asyncio
async def test_authenticate_with_valid_credentials():
    async with AsyncSessionLocal() as session:
        user_service = UserService(session)
        auth_service = AuthService(user_service)

        email = f"login-{uuid4().hex[:8]}@example.com"
        password = "StrongPassword123!"

        user = await auth_service.register(
            email=email,
            password=password,
        )

        result = await auth_service.authenticate(
            email=email,
            password=password,
        )

        assert result is not None
        assert result.id == user.id


@pytest.mark.asyncio
async def test_authenticate_rejects_wrong_password():
    async with AsyncSessionLocal() as session:
        user_service = UserService(session)
        auth_service = AuthService(user_service)

        email = f"wrong-password-{uuid4().hex[:8]}@example.com"

        await auth_service.register(
            email=email,
            password="StrongPassword123!",
        )

        result = await auth_service.authenticate(
            email=email,
            password="WrongPassword123!",
        )

        assert result is None


@pytest.mark.asyncio
async def test_authenticate_rejects_unknown_email():
    async with AsyncSessionLocal() as session:
        user_service = UserService(session)
        auth_service = AuthService(user_service)

        result = await auth_service.authenticate(
            email=f"unknown-{uuid4().hex[:8]}@example.com",
            password="StrongPassword123!",
        )

        assert result is None


@pytest.mark.asyncio
async def test_authenticate_rejects_inactive_user():
    async with AsyncSessionLocal() as session:
        user_service = UserService(session)
        auth_service = AuthService(user_service)

        email = f"inactive-{uuid4().hex[:8]}@example.com"
        password = "StrongPassword123!"

        user = await auth_service.register(
            email=email,
            password=password,
        )

        user.is_active = False
        await session.commit()

        result = await auth_service.authenticate(
            email=email,
            password=password,
        )

        assert result is None


@pytest.mark.asyncio
async def test_authenticate_rejects_soft_deleted_user():
    async with AsyncSessionLocal() as session:
        user_service = UserService(session)
        auth_service = AuthService(user_service)

        email = f"deleted-{uuid4().hex[:8]}@example.com"
        password = "StrongPassword123!"

        user = await auth_service.register(
            email=email,
            password=password,
        )

        from datetime import UTC, datetime

        user.deleted_at = datetime.now(UTC)
        await session.commit()

        result = await auth_service.authenticate(
            email=email,
            password=password,
        )

        assert result is None