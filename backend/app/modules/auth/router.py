
import re

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.dependencies import get_current_user
from app.infrastructure.database.session import get_db_session
from app.modules.auth.jwt import create_access_token
from app.modules.auth.schemas import (
    AuthResponse,
    LoginRequest,
    RegisterRequest,
    TokenResponse,
)
from app.modules.auth.service import AuthService
from app.modules.memberships.models import MembershipRole
from app.modules.memberships.service import MembershipService
from app.modules.tenants.service import TenantService
from app.modules.users.models import User
from app.modules.users.schemas import UserResponse
from app.modules.users.service import UserService

router = APIRouter(
    prefix="/auth",
    tags=["auth"],
)


def build_workspace_name(email: str) -> str:
    local_part = email.split("@", 1)[0].strip()

    if not local_part:
        return "My Workspace"

    return f"{local_part}'s Workspace"


def build_workspace_slug(
    email: str,
    user_id: object,
) -> str:
    local_part = email.split("@", 1)[0].strip().lower()

    local_part = re.sub(
        r"[^a-z0-9]+",
        "-",
        local_part,
    )

    local_part = local_part.strip("-")

    if not local_part:
        local_part = "workspace"

    user_suffix = str(user_id).replace("-", "")[:12]

    return f"{local_part}-workspace-{user_suffix}"


@router.post(
    "/register",
    response_model=AuthResponse,
    status_code=status.HTTP_201_CREATED,
)
async def register(
    data: RegisterRequest,
    session: AsyncSession = Depends(get_db_session),
) -> AuthResponse:
    user_service = UserService(session)
    auth_service = AuthService(user_service)
    tenant_service = TenantService(session)
    membership_service = MembershipService(session)

    try:
        # 1. Create the user.
        user = await auth_service.register(
            email=data.email,
            password=data.password,
        )

        # 2. Create the initial workspace for the new user.
        #
        # TenantService currently commits internally.
        tenant = await tenant_service.create_tenant(
            name=build_workspace_name(data.email),
            slug=build_workspace_slug(
                data.email,
                user.id,
            ),
        )

        # 3. Make the newly registered user the workspace owner.
        #
        # MembershipService currently commits internally.
        await membership_service.create_membership(
            tenant_id=tenant.id,
            user_id=user.id,
            role=MembershipRole.OWNER,
        )

    except ValueError as exc:
        await session.rollback()

        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(exc),
        ) from exc

    except LookupError as exc:
        await session.rollback()

        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(exc),
        ) from exc

    except Exception:
        await session.rollback()
        raise

    access_token = create_access_token(user.id)

    return AuthResponse(
        access_token=access_token,
        token_type="bearer",
        user=UserResponse.model_validate(user),
    )


@router.post(
    "/login",
    response_model=TokenResponse,
)
async def login(
    data: LoginRequest,
    session: AsyncSession = Depends(get_db_session),
) -> TokenResponse:
    user_service = UserService(session)
    auth_service = AuthService(user_service)

    user = await auth_service.authenticate(
        email=data.email,
        password=data.password,
    )

    if user is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password",
            headers={
                "WWW-Authenticate": "Bearer",
            },
        )

    access_token = create_access_token(user.id)

    return TokenResponse(
        access_token=access_token,
        token_type="bearer",
    )


@router.get(
    "/me",
    response_model=UserResponse,
)
async def get_current_user_info(
    current_user: User = Depends(get_current_user),
) -> UserResponse:
    return UserResponse.model_validate(current_user)

