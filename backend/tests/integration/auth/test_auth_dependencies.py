from uuid import uuid4

import jwt
import pytest
from httpx import ASGITransport, AsyncClient

from app.core.config import get_settings
from app.infrastructure.database.session import AsyncSessionLocal
from app.main import app
from app.modules.auth.jwt import create_access_token
from app.modules.users.models import User


@pytest.mark.asyncio
async def test_get_current_user_with_valid_token():
    user_id = uuid4()

    async with AsyncSessionLocal() as session:
        user = User(
            id=user_id,
            email=f"dependency-{uuid4().hex[:8]}@example.com",
            password_hash="hashed-password",
            is_active=True,
        )

        session.add(user)
        await session.commit()

    token = create_access_token(user_id)

    async with AsyncClient(
        transport=ASGITransport(app=app),
        base_url="http://test",
    ) as client:
        response = await client.get(
            "/api/v1/auth/me",
            headers={
                "Authorization": f"Bearer {token}",
            },
        )

    assert response.status_code == 200