from uuid import uuid4

import jwt
import pytest

from app.modules.auth.jwt import (
    create_access_token,
    decode_access_token,
)


def test_create_access_token():
    user_id = uuid4()

    token = create_access_token(user_id)

    assert token
    assert isinstance(token, str)


def test_decode_access_token():
    user_id = uuid4()

    token = create_access_token(user_id)

    result = decode_access_token(token)

    assert result == user_id


def test_access_token_contains_user_id():
    user_id = uuid4()

    token = create_access_token(user_id)

    payload = jwt.decode(
        token,
        options={"verify_signature": False},
    )

    assert payload["sub"] == str(user_id)
    assert "iat" in payload
    assert "exp" in payload


def test_decode_access_token_rejects_invalid_token():
    with pytest.raises(jwt.InvalidTokenError):
        decode_access_token("invalid-token")


def test_decode_access_token_rejects_token_without_subject():
    from app.core.config import get_settings

    settings = get_settings()

    token = jwt.encode(
        {
            "iat": 0,
            "exp": 9999999999,
        },
        settings.jwt_secret_key,
        algorithm=settings.jwt_algorithm,
    )

    with pytest.raises(ValueError, match="Token subject is missing"):
        decode_access_token(token)


def test_decode_access_token_rejects_invalid_subject():
    from app.core.config import get_settings

    settings = get_settings()

    token = jwt.encode(
        {
            "sub": "not-a-uuid",
            "iat": 0,
            "exp": 9999999999,
        },
        settings.jwt_secret_key,
        algorithm=settings.jwt_algorithm,
    )

    with pytest.raises(ValueError, match="Invalid token subject"):
        decode_access_token(token)