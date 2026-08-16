from app.modules.users.models import User
from app.modules.users.service import UserService
from app.modules.auth.security import verify_password


class AuthService:
    def __init__(
        self,
        user_service: UserService,
    ):
        self.user_service = user_service

    async def register(
        self,
        email: str,
        password: str,
    ) -> User:

        existing_user = await self.user_service.get_user_by_email(
            email,
        )

        if existing_user is not None:
            raise ValueError(
                "User with this email already exists"
            )

        return await self.user_service.create_user(
            email=email,
            password=password,
        )

    async def authenticate(
        self,
        email: str,
        password: str,
    ) -> User | None:

        user = await self.user_service.get_user_by_email(
            email,
        )

        if user is None:
            return None

        if not user.is_active:
            return None

        if not verify_password(
            password,
            user.password_hash,
        ):
            return None

        return user