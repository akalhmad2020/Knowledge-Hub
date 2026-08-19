from datetime import UTC, datetime, timedelta
from uuid import UUID

import jwt

from app.core.config import get_settings


def create_access_token(
    user_id: UUID,
) -> str:
    settings = get_settings()

    now = datetime.now(UTC)

    expire = now + timedelta(
        minutes=settings.jwt_access_token_expire_minutes,
    )

    payload = {
        "sub": str(user_id),
        "iat": now,
        "exp": expire,
    }

    return jwt.encode(
        payload,
        settings.jwt_secret_key,
        algorithm=settings.jwt_algorithm,
    )


def decode_access_token(
    token: str,
) -> UUID:
    settings = get_settings()

    payload = jwt.decode(
        token,
        settings.jwt_secret_key,
        algorithms=[settings.jwt_algorithm],
    )

    subject = payload.get("sub")

    if subject is None:
        raise ValueError("Token subject is missing")

    try:
        return UUID(subject)
    except ValueError as exc:
        raise ValueError("Invalid token subject") from exc
